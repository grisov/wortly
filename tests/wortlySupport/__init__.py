# A part of the Wortly add-on for NVDA
# Copyright (C) 2026 Oleksandr Gryshchenko <grisov.nvaccess@mailgw.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

"""Loads the add-on outside NVDA for the tests.

The modules of NVDA are replaced with small stand-ins that record what the add-on does: speech, braille, audio.
wxPython and comtypes are the real ones when they are installed (Windows), otherwise stand-ins with the same names
are used, so the tests also run on other systems. Set the environment variable WORTLY_TESTS_STUB_WINDOWS=1
to use the stand-ins on Windows too. The tests show no windows and play no sound.
"""

import enum
import gettext
import importlib.util
import json
import os
import sys
import tempfile
import types
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

ROOT = Path(__file__).parents[2]
PACKAGE = "wortly"
ADDON_DIR = ROOT / "addon" / "globalPlugins" / PACKAGE
WORDS_DIR = ROOT / "words"

# The options of NVDA for progress bars
progressBars: dict[str, Any] = {}
# What the add-on did, inspected by the tests: spoken sequences, braille messages, callbacks waiting for speech
spoken: list[list[Any]] = []
brailled: list[str] = []
refreshed: list[Any] = []
waitingCallbacks: list[Any] = []
# Functions put into the queue of NVDA, and those delayed with core.callLater
queued: list[Any] = []
delayed: list[Any] = []
# Message dialogs: their texts and the answers for the next ones
dialogs: list[str] = []
dialogAnswers: list[int] = []
players: list[Any] = []
errors: list[str] = []
# Spoken with ui.message
messages: list[str] = []
# The pitches of the beeps
beeps: list[int] = []


class _Options(dict[str, Any]):
	"""The section of the add-on: like in NVDA, a value is checked when it is read, an absent one is the default."""

	def __getitem__(self, name: str) -> Any:
		if not REAL_CONFIGOBJ:
			return super().__getitem__(name)
		spec = module("configuration").confspec[name]
		validator = sys.modules["config"].conf.validator
		return validator.check(spec, super().__getitem__(name)) if name in self else validator.get_default_value(spec)


options: dict[str, Any] = _Options()
# Parameters of the stand-ins: the speech mode, whether the synthesizer supports callbacks, whether NVDA may write
state = types.SimpleNamespace(speechMode=2, callbacks=True, canWrite=True, isInstalled=False, language="uk", windowsLanguage="en", voiceLanguage="uk", synthLanguages=("en", "uk", "be"), canCopy=True, isSpeaking=False)
# The texts copied to the clipboard
copied: list[str] = []
configDir = tempfile.TemporaryDirectory(prefix="wortly-tests-")


def pump() -> None:
	"""Run everything in the queue of NVDA."""
	while queued:
		queued.pop(0)()


def runDelayed() -> None:
	"""Let the time of core.callLater pass."""
	while delayed:
		delayed.pop(0)()


def finishSpeaking() -> None:
	"""The synthesizer has spoken everything: call the callbacks."""
	while waitingCallbacks:
		waitingCallbacks.pop(0).run()


def _module(name: str, **attributes: Any) -> types.ModuleType:
	module = types.ModuleType(name)
	module.__dict__.update(attributes)
	sys.modules[name] = module
	return module


class _Action:
	"""Stands for extensionPoints.Action."""

	def __init__(self) -> None:
		self.handlers: list[Any] = []

	def register(self, handler: Any) -> None:
		self.handlers.append(handler)

	def unregister(self, handler: Any) -> None:
		self.handlers.remove(handler)

	def notify(self) -> None:
		for handler in list(self.handlers):
			handler()


class _Command:
	def __init__(self, value: Any, name: str = "") -> None:
		self.value = value


class LangChangeCommand(_Command):
	"""Stands for the command of NVDA that changes the language."""


class RateCommand(_Command):
	"""Stands for the command of NVDA that changes the rate."""

	def __init__(self, multiplier: float = 1) -> None:
		super().__init__(multiplier)


class CallbackCommand(_Command):
	"""Stands for the command of NVDA that calls a function when the speech reaches it."""

	def run(self) -> None:
		self.value()


class _SpeechMode(enum.IntEnum):
	off = 0
	beeps = 1
	talk = 2
	onDemand = 3


def _speak(sequence: list[Any]) -> None:
	spoken.append(sequence)
	if state.speechMode == _SpeechMode.talk and state.callbacks:
		waitingCallbacks.extend(item for item in sequence if isinstance(item, CallbackCommand))


def _cancelSpeech() -> None:
	sys.modules["speech.extensions"].pre_speechCanceled.notify()  # type: ignore[attr-defined]
	waitingCallbacks.clear()


class FakePlayer:
	"""Stands for nvwave.WavePlayer: collects the audio."""

	def __init__(self, channels: int, samplesPerSec: int, bitsPerSample: int, outputDevice: str = "default") -> None:
		self.format = channels, samplesPerSec, bitsPerSample, outputDevice
		self.data = b""
		self.stops = 0
		self.idles = 0
		players.append(self)

	def feed(self, data: bytes) -> None:
		self.data += data

	def stop(self) -> None:
		self.stops += 1

	def idle(self) -> None:
		self.idles += 1


class _GlobalPlugin:
	def __init__(self, *args: Any, **kwargs: Any) -> None:
		self.isTerminated = False

	def terminate(self) -> None:
		self.isTerminated = True


def _script(description: str = "", **kwargs: Any) -> Any:
	def decorate(function: Any) -> Any:
		function.__doc__ = description
		function.gesture = kwargs.get("gesture")
		return function

	return decorate


class _MessageDialog:
	"""Stands for gui.message.MessageDialog: records the text and answers as the test asks."""

	def __init__(self, parent: Any, message: str, *args: Any, **kwargs: Any) -> None:
		self.message = message

	def __enter__(self) -> "_MessageDialog":
		return self

	def __exit__(self, *exc: object) -> None:
		pass

	def addButton(self, *args: Any, **kwargs: Any) -> None:
		pass

	def addCancelButton(self) -> None:
		pass

	def ShowModal(self) -> int:
		dialogs.append(self.message)
		return dialogAnswers.pop(0)

	@staticmethod
	def alert(message: str, *args: Any) -> None:
		dialogs.append(message)

	@staticmethod
	def blockingInstancesExist() -> bool:
		return False


class _AddonBundle:
	"""Stands for addonHandler.AddonBundle: the package in the tests is only a manifest in JSON."""

	def __init__(self, path: str) -> None:
		self.manifest = json.loads(Path(path).read_bytes())


class DisplayableError(Exception):
	"""Stands for the error of NVDA with a message for the user."""

	def __init__(self, displayMessage: str) -> None:
		super().__init__(displayMessage)
		self.displayMessage = displayMessage


class _Conf(dict[str, Any]):
	spec: dict[str, Any] = {}
	validator: Any = None


def _isInstalled(name: str) -> bool:
	return (
		sys.platform == "win32"
		and os.environ.get("WORTLY_TESTS_STUB_WINDOWS") != "1"
		and importlib.util.find_spec(name) is not None
	)


REAL_WX = _isInstalled("wx")
REAL_COM = _isInstalled("comtypes")
# It is a part of NVDA, but not of Python
REAL_CONFIGOBJ = importlib.util.find_spec("configobj") is not None


def _installWindowsStandIns() -> None:
	"""Replace wxPython and comtypes if they can't be used."""
	if not REAL_WX:
		wx = MagicMock(name="wx")
		for name in ("Dialog", "Panel", "Window", "Button", "TextCtrl", "Choice", "BoxSizer", "MenuItem"):
			setattr(wx, name, type(name, (), {}))
		for name in ("CommandEvent", "CloseEvent", "KeyEvent"):
			setattr(wx, name, type(name, (), {}))
		wx.CallAfter = lambda function, *args: function(*args)
		sys.modules["wx"] = wx
	if not REAL_COM:
		client = _module("comtypes.client", CreateObject=MagicMock(side_effect=OSError("no COM")))
		_module(
			"comtypes",
			client=client,
			COMError=type("COMError", (Exception,), {}),
			COINIT_MULTITHREADED=0,
			CoInitializeEx=lambda flags: None,
			CoUninitialize=lambda: None,
		)


def _createGuiHelper() -> Any:
	"""The part of gui.guiHelper used by the add-on, for the real wxPython."""
	if not REAL_WX:
		return MagicMock(name="guiHelper")
	import wx

	class ButtonHelper:
		def __init__(self, orientation: int) -> None:
			self.sizer = wx.BoxSizer(orientation)

		def addButton(self, *args: Any, **kwargs: Any) -> Any:
			button = wx.Button(*args, **kwargs)
			self.sizer.Add(button)
			return button

	class BoxSizerHelper:
		def __init__(self, parent: Any, orientation: Any = None, sizer: Any = None) -> None:
			self.parent = parent
			self.sizer = sizer or wx.BoxSizer(orientation)

		def addItem(self, item: Any) -> Any:
			self.sizer.Add(getattr(item, "sizer", item))
			return item

		def addLabeledControl(self, label: str, controlClass: Any, **kwargs: Any) -> Any:
			self.sizer.Add(wx.StaticText(self.parent, label=label))
			return self.addItem(controlClass(self.parent, **kwargs))

		addDialogDismissButtons = addItem

	return types.SimpleNamespace(ButtonHelper=ButtonHelper, BoxSizerHelper=BoxSizerHelper, BORDER_FOR_DIALOGS=10)


def _createSettingsPanel() -> Any:
	import wx

	class SettingsPanel(wx.Panel):
		"""Stands for the base class of NVDA."""

		def __init__(self, parent: Any) -> None:
			super().__init__(parent)
			sizer = wx.BoxSizer(wx.VERTICAL)
			self.makeSettings(sizer)
			self.SetSizer(sizer)

	return SettingsPanel


def _installNvda() -> None:
	"""Replace the modules of NVDA used by the add-on."""
	addon = types.SimpleNamespace(name=PACKAGE, path=str(ADDON_DIR.parents[1]), manifest={"summary": "Wortly", "version": "0.1.0"}, isPendingRemove=False, getTranslationsInstance=gettext.NullTranslations)
	_module("addonHandler", getCodeAddon=lambda: addon, AddonBundle=_AddonBundle)
	if REAL_CONFIGOBJ:
		from configobj.validate import Validator

		_Conf.validator = Validator()
	else:
		validate = _module("configobj.validate", ValidateError=type("ValidateError", (Exception,), {}))
		_module("configobj", validate=validate)
	_module("config", conf=_Conf({PACKAGE: options, "audio": {"outputDevice": "default"}, "presentation": {"progressBarUpdates": progressBars}}), isInstalledCopy=lambda: state.isInstalled)
	_module(
		"NVDAState",
		WritePaths=types.SimpleNamespace(configDir=configDir.name),
		shouldWriteToDisk=lambda: state.canWrite,
	)
	log = types.SimpleNamespace(
		error=lambda message, **kwargs: errors.append(message),
		warning=lambda message, **kwargs: None,
		debugWarning=lambda message, **kwargs: None,
	)
	_module("logHandler", log=log)
	_module("globalVars", appArgs=types.SimpleNamespace(secure=False))
	_module("globalPluginHandler", GlobalPlugin=_GlobalPlugin)
	_module("scriptHandler", script=_script)
	_module("inputCore", InputGesture=object)
	_module(
		"queueHandler",
		eventQueue=None,
		queueFunction=lambda queue, function, *args: queued.append(lambda: function(*args)),
	)
	_module("core", callLater=lambda delay, function, *args: delayed.append(lambda: function(*args)))
	focus = types.SimpleNamespace(invalidateCache=lambda: None)
	_module("api", getFocusObject=lambda: focus, copyToClip=lambda text: state.canCopy and not copied.append(text))
	handler = types.SimpleNamespace(message=brailled.append, handleGainFocus=refreshed.append)
	_module("braille", handler=handler)
	_module("languageHandler", getLanguage=lambda: state.language, getWindowsLanguage=lambda: state.windowsLanguage, listNVDALocales=lambda: ["Windows", "de", "de_CH", "en", "ru", "uk"], getLanguageDescription={"uk": "Ukrainian", "be": "Belarusian"}.get)
	_module("tones", beep=lambda pitch, length: beeps.append(pitch))
	_module("ui", message=messages.append)
	_module("nvwave", WavePlayer=FakePlayer, playWaveFile=MagicMock(), fileWavePlayer=None)
	extensions = _module("speech.extensions", pre_speechCanceled=_Action(), pre_speech=_Action())
	commands = _module("speech.commands", LangChangeCommand=LangChangeCommand, RateCommand=RateCommand, SpeechCommand=_Command, CallbackCommand=CallbackCommand)
	_module(
		"speech",
		extensions=extensions,
		commands=commands,
		SpeechMode=_SpeechMode,
		getState=lambda: state,
		getCurrentLanguage=lambda: state.voiceLanguage,
		isSpeaking=lambda: state.isSpeaking,
		speak=_speak,
		cancelSpeech=_cancelSpeech,
	)
	indexReached = object()
	_module(
		"synthDriverHandler",
		synthIndexReached=indexReached,
		getSynth=lambda: types.SimpleNamespace(
			supportedNotifications={indexReached} if state.callbacks else set(),
			languageIsSupported=lambda language: language in state.synthLanguages,
		),
	)
	import wx

	guiHelper = _createGuiHelper()
	nvdaControls = types.SimpleNamespace(SelectOnFocusSpinCtrl=wx.SpinCtrl)
	sysTrayIcon = MagicMock(name="sysTrayIcon")
	mainFrame = types.SimpleNamespace(
		sysTrayIcon=sysTrayIcon,
		prePopup=lambda: None,
		postPopup=lambda: None,
	)
	_module("gui", guiHelper=guiHelper, nvdaControls=nvdaControls, mainFrame=mainFrame)
	_module("gui.settingsDialogs", SettingsPanel=_createSettingsPanel(), NVDASettingsDialog=MagicMock(categoryClasses=[]))
	_module(
		"gui.message",
		MessageDialog=_MessageDialog,
		DialogType=types.SimpleNamespace(STANDARD=0),
		ReturnCode=types.SimpleNamespace(OK=1, CANCEL=0),
		DisplayableError=DisplayableError,
		isModalMessageBoxActive=lambda: False,
	)
	_module("gui.addonGui", promptUserForRestart=MagicMock(name="promptUserForRestart"))
	_module("addonStore", install=_module("addonStore.install", installAddon=MagicMock(name="installAddon")))


def _load() -> types.ModuleType:
	"""Load the add-on with the stand-ins of NVDA."""
	_installWindowsStandIns()
	_installNvda()
	spec = importlib.util.spec_from_file_location(
		PACKAGE,
		ADDON_DIR / "__init__.py",
		submodule_search_locations=[str(ADDON_DIR)],
	)
	assert spec is not None and spec.loader is not None
	package = importlib.util.module_from_spec(spec)
	sys.modules[PACKAGE] = package
	spec.loader.exec_module(package)
	return package


def module(name: str) -> Any:
	"""A module of the add-on by its name without the packages if it is unique, e.g. module("answers")
	or module("texts.words")."""
	found = [value for key, value in sys.modules.items() if f".{key}".endswith(f".{name}") and key.startswith(f"{PACKAGE}.")]
	assert len(found) == 1, (name, found)
	return found[0]


# The options are read already now, with the function above
addon = _load()

# The copy of the word sets in the add-on exists only after the build
for _name in ("configuration", "downloader", "manager", "settings"):
	module(_name).WORDS_FOLDER = WORDS_DIR
