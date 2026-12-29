# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Decodes MP3 files with Media Foundation, a part of Windows: NVDA itself plays only PCM audio.

Import this module only when an MP3 file is to be played: it needs the real comtypes.
The editions of Windows without media features (N) do not have these libraries.
"""

import ctypes
from ctypes import POINTER, byref, c_int64, c_uint32, c_void_p
from ctypes.wintypes import DWORD
from pathlib import Path
from typing import Any, cast

from comtypes import GUID, HRESULT, STDMETHOD, COMError, IUnknown

from .recordings import MAX_SECONDS, SAMPLE_WIDTH, Wave

# The values from the header files of the Windows SDK
_MF_VERSION = 0x00020070
_MFSTARTUP_LITE = 1
_FIRST_AUDIO_STREAM = 0xFFFFFFFD
_ERROR = 1
_END_OF_STREAM = 2
_TYPE_CHANGED = 0x20
# Much more than MAX_SECONDS need, so a wrong file can't keep the thread busy
_MAX_READS = 10000
_MAJOR_TYPE = GUID("{48eba18e-f8c9-4687-bf11-0a74c9f96a8f}")
_SUBTYPE = GUID("{f7e34c9a-42e8-4714-b74b-cb29d72c35e5}")
_CHANNELS = GUID("{37e48bf5-645e-4c5b-89de-ada9e29b696a}")
_RATE = GUID("{5faeeae7-0290-4c31-9e8a-c534f68d9dba}")
_BITS = GUID("{f2deb57f-40fa-4764-aa33-ed4f2d1ff669}")
_AUDIO = GUID("{73647561-0000-0010-8000-00aa00389b71}")
_PCM = GUID("{00000001-0000-0010-8000-00aa00389b71}")


def _method(name: str, *arguments: Any) -> Any:
	return cast(Any, STDMETHOD)(HRESULT, name, list(arguments))


def _unused(count: int, first: int = 0) -> list[Any]:
	"""The methods that are never called, they only keep the places of the others."""
	return [_method(f"_unused{number}") for number in range(first, first + count)]


class _Attributes(IUnknown):
	"""IMFAttributes."""

	_iid_ = GUID("{2cd2d921-c447-44a7-a13c-4adabfc247e3}")
	_methods_ = [
		*_unused(4),
		_method("GetUINT32", POINTER(GUID), POINTER(c_uint32)),
		*_unused(16, 4),
		_method("SetGUID", POINTER(GUID), POINTER(GUID)),
		*_unused(8, 20),
	]


class _MediaType(_Attributes):
	"""IMFMediaType, its own methods are not needed."""

	_iid_ = GUID("{44ae0fa8-ea31-4109-8d2e-4cae4997c555}")
	_methods_ = []


class _Buffer(IUnknown):
	"""IMFMediaBuffer, the last methods are not needed."""

	_iid_ = GUID("{045fa593-8799-42b8-bc8d-8968c6453507}")
	_methods_ = [
		_method("Lock", POINTER(c_void_p), POINTER(DWORD), POINTER(DWORD)),
		_method("Unlock"),
	]


class _Sample(_Attributes):
	"""IMFSample, the last methods are not needed."""

	_iid_ = GUID("{c40a00f2-b93a-4d80-ae8c-5a1c634f58e4}")
	_methods_ = [
		*_unused(8, 28),
		_method("ConvertToContiguousBuffer", POINTER(POINTER(_Buffer))),
	]


class _SourceReader(IUnknown):
	"""IMFSourceReader, the last methods are not needed."""

	_iid_ = GUID("{70ae66f2-c809-4e4f-8915-bdcb406b7993}")
	_methods_ = [
		*_unused(3),
		_method("GetCurrentMediaType", DWORD, POINTER(POINTER(_MediaType))),
		_method("SetCurrentMediaType", DWORD, POINTER(DWORD), POINTER(_MediaType)),
		*_unused(1, 3),
		_method(
			"ReadSample",
			DWORD,
			DWORD,
			POINTER(DWORD),
			POINTER(DWORD),
			POINTER(c_int64),
			POINTER(POINTER(_Sample)),
		),
	]


def readMp3(file: Path) -> Wave:
	"""Decode an MP3 file. COM must be initialized in this thread.

	:param file: the path to the file
	:return: the audio
	:raises OSError: if Windows has no Media Foundation
	:raises ValueError: if the file can't be read or has no suitable audio
	"""
	platform: Any = cast(Any, ctypes).OleDLL("mfplat")
	platform.MFStartup(_MF_VERSION, _MFSTARTUP_LITE)
	try:
		return _decode(platform, file)
	except (COMError, OSError, ValueError) as error:
		# Only the text is kept: the traceback would keep the COM objects too,
		# and they leak if they are released after the shutdown
		reason = str(error)
	finally:
		platform.MFShutdown()
	raise ValueError(f"{file}: {reason}")


def _decode(platform: Any, file: Path) -> Wave:
	reader: Any = POINTER(_SourceReader)()
	library: Any = cast(Any, ctypes).OleDLL("mfreadwrite")
	library.MFCreateSourceReaderFromURL(ctypes.c_wchar_p(str(file)), None, byref(reader))
	wanted: Any = POINTER(_MediaType)()
	platform.MFCreateMediaType(byref(wanted))
	wanted.SetGUID(_MAJOR_TYPE, _AUDIO)
	wanted.SetGUID(_SUBTYPE, _PCM)
	reader.SetCurrentMediaType(_FIRST_AUDIO_STREAM, None, wanted)
	current: Any = POINTER(_MediaType)()
	reader.GetCurrentMediaType(_FIRST_AUDIO_STREAM, byref(current))
	channels, rate, bits = (_getNumber(current, key) for key in (_CHANNELS, _RATE, _BITS))
	if bits != SAMPLE_WIDTH * 8 or channels not in (1, 2) or rate <= 0:
		raise ValueError("unsupported format")
	limit = rate * channels * SAMPLE_WIDTH * MAX_SECONDS
	data = bytearray()
	for _number in range(_MAX_READS):
		flags, sample = DWORD(), cast(Any, POINTER(_Sample)())
		reader.ReadSample(_FIRST_AUDIO_STREAM, 0, None, byref(flags), None, byref(sample))
		if sample:
			data += _getBytes(sample)
		if flags.value & (_ERROR | _TYPE_CHANGED):
			raise ValueError("damaged, or the format changes in the middle")
		if flags.value & _END_OF_STREAM or len(data) >= limit:
			break
	if not data:
		raise ValueError("no audio")
	return Wave(bytes(data[:limit]), channels, rate)


def _getNumber(mediaType: Any, key: GUID) -> int:
	value = c_uint32()
	mediaType.GetUINT32(key, byref(value))
	return value.value


def _getBytes(sample: Any) -> bytes:
	buffer: Any = POINTER(_Buffer)()
	sample.ConvertToContiguousBuffer(byref(buffer))
	address, length = c_void_p(), DWORD()
	buffer.Lock(byref(address), None, byref(length))
	try:
		return ctypes.string_at(address, length.value)
	finally:
		buffer.Unlock()
