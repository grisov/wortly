# Wortly

* Autor: Oleksandr Gryshchenko
* Version: 0.6.0
* NVDA-Kompatibilität: 2026.3 und neuer
* Download: [Versionen der Erweiterung][1]

Wortly hilft blinden und sehbehinderten Menschen, mit NVDA deutsche Wörter zu lernen. Die Erweiterung spricht die Übersetzung eines Wortes oder spielt das Wort auf Deutsch ab, und Sie geben die Antwort ein. Das Lernen beruht auf Karteikarten und zeitlich verteilter Wiederholung: Wörter, bei denen Sie Fehler machen, kommen häufiger wieder, und gut bekannte Wörter seltener.

Die Erweiterung enthält 34 Lernsets mit insgesamt 798 Einträgen. Die Wörter und Sätze sind ins Ukrainische und ins Belarussische übersetzt.

## Installation
1. Laden Sie die Datei mit der Endung `.nvda-addon` von der [Seite mit den Versionen][1] herunter.
2. Drücken Sie im Datei-Explorer bei laufendem NVDA die Eingabetaste auf dieser Datei, bestätigen Sie die Installation und starten Sie NVDA neu.
3. Wenn es in Windows keine deutsche Stimme gibt, fügen Sie eine hinzu: Windows-Einstellungen, Zeit und Sprache, Spracherkennung. Ohne sie spricht NVDA selbst die Wörter, für die es keine Aufnahme gibt.

## Das erste Training
1. Öffnen Sie das NVDA-Menü, Werkzeuge, Wortly. Der Fokus steht auf dem Schalter „Heutiges Training“.
2. Drücken Sie die Eingabetaste. Die Erweiterung wählt die Wörter und die Übungen selbst aus. Neue Wörter stammen aus dem Lernset, das in der Liste nach diesem Schalter gewählt ist.
3. Hören Sie sich die Frage an. Neue Wörter beginnen mit der leichtesten Übung: Ein deutsches Wort wird abgespielt, und Sie geben seine Übersetzung ein. Der Fokus steht bereits im Antwortfeld.
4. Drücken Sie die Eingabetaste, um die Antwort zu prüfen, und noch einmal die Eingabetaste, um zum nächsten Wort zu gehen. Wenn Sie die Antwort nicht wissen, lassen Sie das Feld leer und drücken Sie die Eingabetaste: Die richtige Antwort wird genannt und ein Fehler gezählt. Nach einem Fehler bittet die Erweiterung Sie, die richtige Antwort einzugeben, erst dann geht es mit der Eingabetaste weiter.
5. Am Ende hören Sie das Ergebnis. Wenn es Fehler gab, gibt es auch eine Liste der schwierigen Wörter und den Schalter „Fehler noch einmal üben“. Schließen Sie das Fenster mit Escape und kommen Sie morgen wieder.

NVDA+W öffnet die Erweiterung sofort, und NVDA+I startet das heutige Training ohne das Startfenster. Diese Tastenkombinationen können Sie in NVDA im Dialog für die Tastenbefehle, Kategorie „Wortly“, ändern.

## Tasten im Trainingsfenster
* Eingabetaste: die Antwort prüfen, danach zum nächsten Wort gehen. Nach einem Fehler geben Sie zuerst die richtige Antwort ein; die Eingabetaste im leeren Feld nennt sie noch einmal.
* F2: die Frage wiederholen. Wenn die Übungen während des Trainings wechseln, wird auch der Name der Übung genannt.
* F3: Aussprache. Drücken Sie F3 noch einmal, um dasselbe langsam zu hören. Vor dem Prüfen der Antwort funktioniert sie nur, wenn die Frage selbst ein deutsches Wort ist.
* F4: Hinweis, jedes Mal ein Buchstabe mehr. In den Übungen mit Artikel ist der erste Hinweis der ganze Artikel, bei den fehlenden Buchstaben füllt ein Hinweis die nächste Lücke, bei den drei Formen der Verben nennt er die nächste Form, bei ganzen Sätzen das nächste Wort. Während Sie nach einem Fehler die richtige Antwort eingeben, nennt F4 sie noch einmal.
* F5: die richtige Antwort buchstabieren, nachdem Ihre Antwort geprüft wurde.
* F6: Stand des Trainings.
* F7: Ihre Antwort ist auch richtig. Die Erweiterung speichert Ihre Übersetzung und akzeptiert sie von nun an. Ein weiterer Druck auf F7 nimmt das zurück. Nach einem Fehler geht es um Ihre erste Antwort, und die richtige muss nicht mehr eingegeben werden.
* F8: das Wort und Ihre Antwort kopieren, um einen Fehler zu melden. Nach einem Fehler ist das ebenfalls Ihre erste Antwort.
* Escape: das Fenster schließen. Alle geprüften Antworten sind bereits gespeichert.

Dieselben Aktionen gibt es auch als Schalter. Das Fenster enthält außerdem schreibgeschützte Felder mit der Frage und mit dem Ergebnis, in denen Sie den Text Buchstabe für Buchstabe lesen können.

## Eigene richtige Antworten und Fehler in Wörtern
Wenn die Erweiterung Ihre Übersetzung nicht kennt, Sie aber sicher sind, dass sie richtig ist, drücken Sie nach dem Prüfen der Antwort F7. Der Fehler wird zurückgenommen, auch im Lernfortschritt und in der Statistik, und die Übersetzung wird in allen Lernsets akzeptiert, die dieses Wort enthalten.

* Das funktioniert in den Übungen, in denen Sie übersetzen: aus dem Deutschen, ins Deutsche und Substantive mit Artikel nach der Übersetzung. Geben Sie in der letzten das Substantiv mit seinem Artikel ein.
* Wenn Sie mehrere Übersetzungen durch Kommas getrennt eingegeben haben, werden alle unbekannten gespeichert.
* Mit F7 können Sie auch eine früher gespeicherte Übersetzung zurücknehmen: Geben Sie sie erneut ein, prüfen Sie die Antwort und drücken Sie F7.
* Das Fenster „Wörter kennenlernen“ führt die gespeicherten Übersetzungen zusammen mit den anderen auf.

Wenn ein Wort, seine Übersetzung oder seine Aussprache falsch ist, drücken Sie nach dem Prüfen der Antwort F8. Das Wort, die Übung, die Frage, die richtige Antwort und Ihre Antwort werden in die Zwischenablage kopiert. Fügen Sie sie in eine Nachricht an den Autor der Erweiterung oder an die Person ein, von der Sie sie erhalten haben, und schreiben Sie, was falsch ist. Die Erweiterung selbst sendet nichts.

## Nach einem Fehler
Die Erweiterung erklärt den Fehler, nennt die richtige Antwort und bittet Sie, sie einzugeben. Das Antwortfeld ist dann leer und heißt „Richtige Antwort eingeben“.

* Alles, was die Übung akzeptiert, ist auch hier richtig, zum Beispiel ein Synonym. Wenn nach dem fehlenden Wort im Satz gefragt wurde, geben Sie nur dieses Wort ein.
* Ein neuer Fehler wird wieder erklärt und die richtige Antwort noch einmal genannt. Die Eingabetaste im leeren Feld wiederholt die Erklärung, wenn Sie sie nicht zu Ende gehört haben, und danach nur die richtige Antwort. Auch F4 nennt sie, und F5 buchstabiert sie. F3 spielt das deutsche Wort ab, ist die Antwort eine Übersetzung, benutzen Sie also F4 und F5.
* Das Eingeben der richtigen Antwort ist nur eine Übung: Es zählt nicht als richtige Antwort und erscheint nicht in der Statistik. Jeder neue Fehler dabei zählt aber, das Wort kommt dann öfter wieder, siehe „Wiederholung“.
* Wenn die Hinweise die ganze Antwort verraten haben und Sie sie richtig eingegeben haben, müssen Sie sie nicht noch einmal eingeben.
* Wenn Sie das Fenster schließen, bevor die richtige Antwort eingegeben ist, wird das Wort im nächsten Training desselben Tages noch einmal abgefragt, sofern es nicht schon auf morgen verschoben ist.

Um gleich nach der Erklärung weiterzugehen, deaktivieren Sie in den Einstellungen das Kontrollkästchen „Nach einem Fehler die richtige Antwort eingeben“.

## Eingabe der Antworten
* Ohne deutsche Tastaturbelegung geben Sie ae, oe, ue und ss statt ä, ö, ü und ß ein. Ein einfaches a, o oder u statt eines Umlauts ist ein Fehler.
* Ein kleingeschriebenes Substantiv wird mit einer Anmerkung akzeptiert.
* Groß- und Kleinschreibung, Betonungszeichen und die Art des Apostrophs spielen in den Übersetzungen keine Rolle. Sie können mehrere Übersetzungen durch Kommas getrennt eingeben, dann müssen alle richtig sein.
* Wenn ein Buchstabe einer anderen Tastaturbelegung eingegeben wurde, zum Beispiel ein lateinisches i in einem ukrainischen oder belarussischen Wort, weist die Erweiterung darauf hin: Solche Buchstaben können gleich klingen.

## Heutiges Training
Ein Training über alle Lernsets, das für jeden Tag ausreicht. Der Schalter nennt, wie viele Wörter zu wiederholen sind und wie viele neue aus dem gewählten Lernset hinzukommen. Wenn das Lernset keine neuen Wörter mehr hat, schlägt die Erweiterung ein anderes vor.

* Ein neues Wort durchläuft die Übungen von leicht bis schwer: Übersetzung aus dem Deutschen (eine Zahl, eine Uhrzeit oder ein Preis wird stattdessen in Ziffern eingegeben), fehlende Buchstaben, Übersetzung ins Deutsche, Diktat (bei Substantiven mit Artikel) und danach der Plural der Substantive oder die drei Formen der unregelmäßigen Verben und am Ende das fehlende Wort im Satz und die Präposition darin. Die nächste Übung beginnt an einem anderen Tag, nachdem die vorherige richtig beantwortet wurde, ihre Fehler überwunden sind (siehe „Wiederholung“) und sonst nichts zu diesem Wort zu wiederholen ist.
* Die Übersetzung aus dem Deutschen und die fehlenden Buchstaben bereiten nur auf die Übersetzung ins Deutsche vor, deshalb werden sie nach einer richtigen Antwort nicht wiederholt. Gab es Fehler, werden sie am nächsten Tag oder an mehreren Tagen hintereinander noch einmal abgefragt, und erst dann geht das Wort weiter. Dasselbe gilt für das fehlende Wort und die Präposition im Satz: Auch eine solche Frage wird nach einer richtigen Antwort nicht wiederholt, damit mehr Platz für neue Wörter bleibt; um sie zu wiederholen, trainieren Sie diese Übung einzeln. Sie wartet, bis die anderen Wiederholungen desselben Wortes erledigt sind, und nimmt zusammen mit der Konjugation höchstens ein Viertel des Trainings ein. Nach der Aktualisierung auf die Version mit dieser Übung kommen die schon gelernten Wörter deshalb nach und nach an die Reihe, obwohl der Schalter sie alle auf einmal zählt. Alle anderen Übungen, die Sie begonnen haben, werden an ihren Tagen wiederholt, auch die, die Sie einzeln trainieren.
* Nach jedem Wort wird nur einmal am Tag gefragt, abgesehen von den Wiederholungen nach einem Fehler. Wenn dasselbe deutsche Wort in mehreren Lernsets vorkommt, wird es nur einmal abgefragt, und es ist nicht neu, wenn Sie es aus einem anderen Lernset kennen.
* Die Konjugation wird nur wiederholt, wenn Sie sie einzeln begonnen haben, und sie nimmt höchstens ein Viertel des Trainings ein. Ein Verb, das nur in der Konjugation abgefragt wurde, ist weiterhin ein neues Wort.
* Die Übung kann mit jeder Frage wechseln. Ihr kurzer Name wird beim Wechsel gesprochen, und die Beschriftung des Antwortfelds sagt, was einzugeben ist. Die Übersetzungen aus dem Deutschen kommen zuletzt, sodass Sie die Tastaturbelegung nur einmal umschalten.
* Ein Training hat höchstens 40 Fragen. Die am längsten überfälligen Wörter kommen zuerst, neue Wörter kommen nur hinzu, wenn Platz ist. Wenn etwas übrig bleibt, zum Beispiel nach einer langen Pause, nennt das Ergebnis die Anzahl der Wörter, und der Schalter „Training fortsetzen“ macht mit ihnen weiter. Die Wiederholungen nach Fehlern zählen nicht zu dieser Grenze.

Die Höchstzahl der Fragen können Sie in den Einstellungen ändern. Jedes neue Wort bringt an den folgenden Tagen Wiederholungen mit sich, deshalb lässt die Grenze von 40 Platz für etwa 2 neue Wörter am Tag und die Grenze von 120 für etwa 6.

## Eine einzelne Übung
Wählen Sie im Startfenster ein Lernset und eine Übung und drücken Sie „Starten“. Die Erweiterung merkt sich Ihre letzte Auswahl.

* Die Liste der Lernsets nennt, wie viele Wörter heute in der gewählten Übung zu wiederholen sind. Um ein Lernset zu finden, drücken Sie den ersten Buchstaben seines Titels, bei Bedarf mehrmals.
* Wenn ein Lernset nicht zur Übung passt, zum Beispiel weil es nur Verben enthält und es in der Übung um Substantive geht, steht in der Liste „nicht für diese Übung“, und der Schalter „Starten“ sagt, was Sie stattdessen wählen können.
* Das Training enthält alle Wörter, die heute zu wiederholen sind, und einige neue. Wenn es nichts zu wiederholen gibt, können Sie trotzdem üben; richtige Antworten ändern dann die Termine der nächsten Wiederholungen nicht.

## Übungen
Es gibt siebzehn Übungen, von der leichtesten bis zur schwersten.

* Übersetzung aus dem Deutschen, nach Gehör: Das deutsche Wort wird abgespielt, Sie geben eine seiner Übersetzungen ein. Auch seltenere Übersetzungen werden akzeptiert, obwohl die richtige Antwort sie nicht aufführt.
* Zahlen, Uhrzeiten und Preise, nach Gehör: Eine Zahl, eine Uhrzeit oder ein Preis wird abgespielt, Sie geben sie in Ziffern ein, zum Beispiel 47, 3:15 oder 2,50. Die üblichen Schreibweisen werden akzeptiert: 3.15 und 15:15 für „Viertel nach drei“, 2.50 für 2,50. Stunden nach zwölf und null Uhr, zum Beispiel „sechzehn Uhr dreißig“, geben Sie genau ein: 16:30. Einheiten können Sie auch eingeben, aber nur die richtigen: „16 Euro 30“ ist keine Uhrzeit. Im heutigen Training ersetzt diese Übung bei solchen Wörtern die Übersetzung aus dem Deutschen.
* Fehlende Buchstaben: NVDA spricht die Übersetzung und buchstabiert das deutsche Wort mit Lücken anstelle einiger Buchstaben, Sie geben das ganze Wort ein. Das Fenster und die Braillezeile zeigen die Lücken als „_“.
* Übersetzung ins Deutsche: NVDA spricht die Übersetzung, Sie geben das deutsche Wort ein. Ein Substantiv kann mit seinem Artikel eingegeben werden; auf einen falschen Artikel wird hingewiesen, das Wort gilt aber trotzdem als richtig.
* Diktat, nach Gehör: Ein beliebiges deutsches Wort wird abgespielt, Sie geben es ein. Ein Synonym wird nicht akzeptiert.
* Substantive mit Artikel, nach Gehör: Ein Substantiv wird ohne Artikel abgespielt, Sie geben beides ein, zum Beispiel „der Arzt“.
* Substantive mit Artikel, nach der Übersetzung: dieselbe Antwort, aber die Frage ist die Übersetzung. Auch ein Synonym mit seinem eigenen Artikel wird akzeptiert.
* Plural der Substantive: NVDA spricht die Übersetzung, dann wird das Substantiv mit Artikel abgespielt, zum Beispiel „der Arzt“; Sie geben den Plural ein, „Ärzte“ oder „die Ärzte“. Ein falscher Artikel führt nur zu einer Anmerkung. Wenn der Plural aber wie der Singular aussieht, etwa bei „die Enkel“, ist er ein Fehler: „der Enkel“ ist der Singular.
* Konjugation der Verben, vier Übungen: Präsens, Futur I, Perfekt und Präteritum. NVDA spricht die Übersetzung, die Zeitform und die Person, dann wird der Infinitiv abgespielt. Für „gehen, Präteritum, du“ geben Sie „gingst“ oder „du gingst“ ein; bei „er/sie/es“ und „sie/Sie“ wird jedes der Pronomen akzeptiert. Verschiedene Verben und Personen sind gemischt, damit Sie sich an jede Form erinnern, statt die vorherige abzuwandeln.
* Drei Formen der Verben: Die Frage besteht aus der Übersetzung und dem Infinitiv, Sie geben Präsens, Präteritum und Perfekt ein, zum Beispiel „geht, ging, ist gegangen“. Trennen Sie die Formen durch Kommas oder Leerzeichen. „ist“ oder „hat“ kann weggelassen werden; wird es eingegeben, muss es richtig sein. Bei einem trennbaren Verb geben Sie „steigt ein, stieg ein, ist eingestiegen“ ein. Bei einem Fehler sagt die Erweiterung, welche Form falsch ist und warum.
* Fehlendes Wort im Satz: NVDA spricht die Übersetzung eines Satzes und sagt, das wievielte Wort fehlt, dann wird der deutsche Satz mit einer Pause an dieser Stelle abgespielt. Geben Sie das Wort in der Form ein, die der Satz verlangt, zum Beispiel „Sprachen“ und nicht „Sprache“. Bei einem trennbaren Verb geben Sie beide Teile ein: „fülle aus“ für „Ich ... das Formular ...“. Im Fenster und auf einer Braillezeile steht für die Lücke „___“.
* Präposition im Satz: dasselbe, aber es fehlt die Präposition, zusammen mit ihrem Artikel, falls es einen gibt. Für „Das Buch liegt ... Tisch“ geben Sie zum Beispiel „auf dem“ ein: Der Fall des Artikels hängt von der Präposition ab und davon, ob der Satz sagt, wo etwas ist oder wohin es sich bewegt.
* Satz aus gemischten Wörtern: NVDA spricht die Übersetzung, dann werden die Wörter des Satzes in zufälliger Reihenfolge abgespielt, nur das erste steht an seinem Platz. Sie geben den ganzen Satz ein. Abgefragt werden nur Sätze mit mindestens vier Wörtern.
* Satzdiktat, nach Gehör: Ein Satz wird abgespielt, Sie geben ihn ein.

In Sätzen spielen die Satzzeichen keine Rolle, Zahlen werden als Wörter geschrieben, und ein kleingeschriebenes Substantiv führt nur zu einer Anmerkung. Nach einem Fehler sagt die Erweiterung, welches Wort fehlt, überflüssig oder falsch ist oder dass nur die Reihenfolge der Wörter nicht stimmt. Sind mehr als drei Wörter falsch, nennt sie nur die richtige Antwort. Die Sätze sind die Beispiele zu den Wörtern, sie sind wie die Wörter mit beiden Stimmen aufgenommen. Nur den Satz mit der Lücke und die gemischten Wörter spricht eine deutsche Stimme von Windows.

Manche Wörter werden nicht in jeder Übung abgefragt: Substantive ohne Plural nicht beim Plural der Substantive, Substantive, die nur im Plural verwendet werden, wie „Eltern“, weder dort noch in den Übungen mit Artikel, und unpersönliche Verben wie „regnen“ nicht in der Konjugation.

## Wiederholung
* Eine richtige Antwort verschiebt die nächste Wiederholung um 1, 3, 7, 14, 30, 60, 120 und dann 240 Tage.
* Nach einem Fehler kommt das Wort im selben Training nach etwa drei anderen Wörtern wieder und dann am nächsten Tag. Nach zwei Fehlern müssen Sie sich im selben Training zweimal daran erinnern, nach drei oder mehr dreimal, und die Pausen wachsen: etwa drei, sechs und zehn andere Wörter. Eine Antwort mit Hinweis zählt dabei nicht. Mit einem neuen Fehler beginnt das von vorn. Auch die Fehler beim Eingeben der richtigen Antwort zählen.
* Nach sechs Fehlern in einem Wort wird es auf morgen verschoben, und die Erweiterung sagt es Ihnen.
* Nach zwei Fehlern wird das Wort an den nächsten zwei Tagen wiederholt, nach drei oder mehr an den nächsten drei Tagen, und erst dann nach 3, 7 und mehr Tagen. Eine richtige Antwort mit Hinweis zählt nicht als ein solcher Tag.
* Ein Wort, das Sie gut kennen, also ab Stufe 5, beginnt nach einem einzelnen Fehler nicht von vorn: Es fällt um drei Stufen, wird am nächsten Tag abgefragt und geht von dort aus weiter. Ist die Antwort noch einmal falsch, bevor Sie sich richtig an das Wort erinnert haben, kehrt es auf Stufe 0 zurück.
* Eine Antwort mit Hinweis verlängert den Abstand nicht. Wenn die Hinweise die ganze Antwort verraten haben, zählt sie als Fehler, auch wenn sie richtig eingegeben wird.
* Jede Übung hat für jedes Wort einen eigenen Lernfortschritt, die Konjugation für jedes Verb, jede Zeitform und jede Person.
* Die beiden Übungen mit Artikel teilen sich den Lernfortschritt, aber Artikel und Wort werden getrennt bewertet und wiederholt, auch nach Hinweisen: Der erste Hinweis ist der ganze Artikel, danach zählt der Artikel also als Fehler.

Ein Wort beginnt auf Stufe 0, jede richtige Wiederholung erhöht die Stufe, ein Fehler setzt sie auf 0 zurück oder senkt sie ab Stufe 5 um drei Stufen, und die höchste Stufe ist 8.

Der Lernfortschritt wird im Ordner `wortly` der Benutzerkonfiguration von NVDA gespeichert: `progress.json`, Ihre eigenen richtigen Antworten `answers.json` und der Verlauf der Antworten `history.jsonl`. Wenn die Datei mit dem Lernfortschritt oder mit Ihren Antworten beschädigt ist, wird sie unter einem anderen Namen aufbewahrt.

An jedem Trainingstag kopiert die Erweiterung außerdem den Lernfortschritt und Ihre eigenen Antworten in den Ordner `backups` daneben und bewahrt die letzten sieben Kopien auf. Wenn eine Datei fehlt oder beschädigt ist, wird sie aus der neuesten Kopie wiederhergestellt, und eine Meldung nennt deren Datum. Um ganz von vorn zu beginnen, löschen Sie `progress.json` zusammen mit dem Ordner `backups`.

## Wörter kennenlernen
Der Schalter „Wörter kennenlernen“ im Startfenster öffnet die Wörter des gewählten Lernsets, damit Sie sie vor dem Training anhören können. Das erste Element ist die Liste der Wörter, zum Beispiel „der Arzt - лікар“. Danach folgt ein schreibgeschütztes Feld mit allem über das gewählte Wort: Artikel, Plural oder die drei Formen eines Verbs, alle Übersetzungen, die Synonyme, ein Beispiel mit Übersetzung und Ihr Lernfortschritt in jeder Übung.

* F3 oder Eingabetaste in der Liste: Aussprache des Wortes mit seinem Artikel. Wird F3, F4 oder F6 noch einmal gedrückt, ist dasselbe langsam zu hören.
* F4: Aussprache des Plurals eines Substantivs oder der drei Formen eines Verbs.
* F5: das Wort buchstabieren.
* F6: Aussprache des Beispiels.
* Escape: zurück zum Startfenster.

## Statistik
Der Schalter „Statistik“ im Startfenster öffnet ein Fenster, das zuerst nennt, wie viele Wörter Sie begonnen und gelernt haben und wie viele Antworten Sie heute und in den letzten 7 Tagen gegeben haben, mit dem Anteil der richtigen. Ein Wort ist gelernt, wenn seine Übersetzung ins Deutsche mindestens Stufe 4 erreicht hat. Ein Wort, das in mehreren Lernsets vorkommt, wird in der Gesamtzahl einmal gezählt. Ein Verb, das nur in der Konjugation abgefragt wurde, zählt nicht als begonnen.

Danach folgen zwei Listen: die Lernsets, jeweils mit der Anzahl der begonnenen und gelernten Wörter, und bis zu 20 Wörter, bei denen Sie in den letzten 30 Tagen die meisten Fehler gemacht haben. Der Schalter „Schwierige Wörter üben“ startet ein Training mit ihnen: Jedes Wort wird in der Übung abgefragt, die für dieses Wort die schwerste war. Escape führt zurück zum Startfenster.

Um auf einem anderen Computer weiterzulernen, drücken Sie „Lernfortschritt exportieren“: Die Erweiterung speichert den Lernfortschritt, Ihre eigenen richtigen Antworten und den Verlauf der Antworten in einer Datei. Kopieren Sie sie und drücken Sie auf dem anderen Computer im selben Fenster „Lernfortschritt importieren“. Dort geht nichts verloren: Für jedes Wort bleibt das Ergebnis der späteren Antwort erhalten, Sie können also an zwei Computern lernen und die Datei in beide Richtungen übertragen. Die Einstellungen der Erweiterung sind nicht in der Datei. Sie enthält aber die von Ihnen eingegebenen Antworten; geben Sie sie deshalb nicht weiter, wenn andere diese nicht sehen sollen.

## Lernsets
Die Wörter der Stufe A1 sind nach Situationen geordnet, nicht nach Kategorien: Wörter einer Kategorie, zum Beispiel nur Farben oder nur Obst, werden leicht verwechselt, wenn man sie zusammen lernt. Die unregelmäßigen Verben sind nach dem Muster ihres Vokalwechsels geordnet, sodass auch das Muster selbst gelernt wird.

* Stufe A1: sich kennenlernen, die Familie, die Wohnung, Einkaufen, im Restaurant, in der Stadt, Verkehr und Reisen, Uhrzeit und Tagesablauf, Arbeit, Lernen, Wetter und Kleidung, Freizeit, auf dem Amt und in der Bank, Telefon und Computer, beim Arzt, Höflichkeit, Fragewörter und kleine Wörter, Zahlen, größere Zahlen und Jahre, Uhrzeit, Preise, Wochentage und Feste, Monate und Jahreszeiten, Körper und Gesundheit, Lebensmittel und Küche, Haushalt, Menschen und Gefühle, Dinge beschreiben, tägliche Aktivitäten, Natur und Tiere.
* Unregelmäßige Verben, Stufen A1-A2: Präteritum mit a; ei - ie und ie - o; a - u und a - ie; die wichtigsten und besondere.

## Eigene Lernsets
Sie können selbst Wörter hinzufügen, zum Beispiel aus Ihrem Lehrbuch. Der Schalter „Meine Lernsets“ im Startfenster öffnet den Ordner `sets` im Ordner der Erweiterung; eine Datei darin erklärt, wie man ein Lernset schreibt. Jede Textdatei ist ein Lernset, und der Name der Datei ist sein Name in der Liste. Ihre Lernsets stehen am Ende der Liste.

Schreiben Sie jedes Wort in eine eigene Zeile: das deutsche Wort, das Zeichen `=` und die Übersetzung. Zum Beispiel:

```
der Garten, die Gärten = сад; садок
> Der Garten ist groß. = Сад великий.
das Schloss, die Schlösser = замок (на дверях)
schnell = швидко; швидкий
```

* Substantive schreibt man mit dem Artikel und nach einem Komma den Plural, wenn Sie ihn lernen möchten.
* Mehrere Übersetzungen trennt man mit einem Semikolon: Alle sind richtige Antworten, gefragt wird nach der ersten. Eine Erläuterung in Klammern nach der ersten wird mit der Frage gesprochen.
* In der nächsten Zeile kann ein Beispielsatz mit seiner Übersetzung stehen, er beginnt mit dem Zeichen `>`. Er wird für die Übungen mit Sätzen gebraucht.
* Zeilen, die mit `#` beginnen, sind Kommentare.

Schließen Sie nach dem Speichern der Datei das Fenster von Wortly und öffnen Sie es wieder. Wenn eine Zeile einen Fehler hat, nennt die Erweiterung die Datei, die Zeile und den Fehler und verwendet die übrigen Zeilen. Ihre Wörter werden im heutigen Training mit allen anderen wiederholt und von der deutschen Stimme von Windows gesprochen, da es für sie keine Aufnahmen gibt. Die Übungen zu Verbformen, Zahlen und Präpositionen funktionieren mit ihnen nicht.

Der Lernfortschritt gehört zum Namen der Datei und zum deutschen Wort: Wenn Sie die Datei umbenennen, werden ihre Wörter wieder neu. Der exportierte Lernfortschritt enthält diese Dateien nicht, kopieren Sie deshalb auch den Ordner `sets` auf den anderen Computer.

## Deutsche Aussprache
Die Aufnahmen der Wörter gehören nicht zur Erweiterung, sie lädt sie getrennt herunter. Kurz nach dem Start von NVDA nennt ein Fenster ihren Umfang und fragt, ob sie heruntergeladen werden sollen. Es unterbricht nie ein Training.

* Herunterladen: Bis die Aufnahmen bereit sind, wird ein Fenster angezeigt, und NVDA piept oder spricht in regelmäßigen Abständen, je nach den NVDA-Einstellungen für Fortschrittsbalken. Der Schalter „Im Hintergrund fortsetzen“ oder Escape schließt das Fenster, beendet aber nicht das Herunterladen: Sie können ein Training beginnen, und NVDA meldet das Ergebnis später. Wenn NVDA oder der Computer in dieser Zeit ausgeschaltet wird, wird nichts beschädigt: Der Rest wird nach dem nächsten Start heruntergeladen. Danach sucht die Erweiterung einmal täglich nach neuen und korrigierten Aufnahmen und lädt sie ohne Nachfrage im Hintergrund herunter. Wenn sie aktualisiert sind, sagt NVDA es einmal, während eines Trainings erst danach.
* Später oder Escape: Die Frage wird am nächsten Tag erneut gestellt.
* Nicht mehr anbieten: Die Aufnahmen werden nicht heruntergeladen. Sie können das jederzeit in den Einstellungen ändern.

Die Aufnahmen werden im Ordner `%LOCALAPPDATA%\wortly\audio` gespeichert, deshalb kopiert NVDA sie nicht zusammen mit seinen Einstellungen auf den Anmeldebildschirm. Eine portable Version von NVDA speichert sie im Ordner `wortly\audio` ihrer Benutzerkonfiguration. Nach dem Herunterladen ist für sie keine Internetverbindung mehr nötig. Wenn Sie eigene Dateien in den Ordner eines Lernsets gelegt haben, ändert die Erweiterung diesen Ordner nicht; um die veröffentlichten Aufnahmen zu erhalten, löschen Sie ihn. Beim Entfernen der Erweiterung werden die heruntergeladenen Aufnahmen gelöscht, Ihr Lernfortschritt und Ihre eigenen Dateien bleiben jedoch erhalten. Eine Aktualisierung löscht nichts. Die Stimmen sind synthetisch.

Solange die Aufnahmen nicht heruntergeladen sind oder wenn es für ein Wort keine Aufnahme gibt, wird eine deutsche Stimme von Windows verwendet, und wenn auch diese fehlt, spricht NVDA das Wort selbst. Die Sprachausgabe von NVDA wird dabei nicht geändert. Aufgenommen sind die Wörter, die Substantive mit Artikel und im Plural, die drei Formen eines Verbs, Präsens und Präteritum und die Beispielsätze. Futur und Perfekt, den Satz mit der Lücke und die gemischten Wörter spricht immer eine deutsche Stimme.

## Erinnerung
Wenn Sie in der Zeit, die in den Einstellungen gewählt ist, nicht trainiert haben und es etwas zu lernen gibt, erinnert Sie die Erweiterung daran und nennt die Anzahl der wartenden Wörter. Ein neuer Tag beginnt um 5 Uhr morgens, damit Sie um Mitternacht nicht gestört werden.

* Per Sprachausgabe: nur ein Satz. Er wird gesprochen, wenn NVDA schweigt und Tastatur und Maus seit 10 Sekunden nicht benutzt wurden. Wenn der Computer länger als 5 Minuten nicht benutzt wurde, wartet die Erweiterung, bis Sie zurück sind. Wenn während des Satzes und in den 10 Sekunden danach weder Tastatur noch Maus benutzt werden, hat ihn wahrscheinlich niemand gehört, deshalb erinnert die Erweiterung nach einer Stunde noch einmal. Andernfalls kommt die nächste Erinnerung nach der in den Einstellungen gewählten Zeit.
* Mit einem Fenster: Es erscheint nach derselben Pause. Der Schalter „Wortly öffnen“ öffnet die Erweiterung, der Schalter „Schließen“ oder Escape schließt das Fenster bis zum nächsten Mal.

Die Erinnerung unterbricht nie ein Training oder einen Dialog von NVDA.

## Einstellungen
Die Kategorie „Wortly“ in den NVDA-Einstellungen hat vier Gruppen von Optionen. NVDA nennt den Namen der Gruppe, wenn Sie sie erreichen. Allgemein: die Sprache und die Aktualisierungen. Aussprache: von der Stimme der Aufnahmen bis zu ihrem Stand. Training: die Anzahl der Wörter und Fragen und die Korrektur von Fehlern. Erinnerungen: wie oft und auf welche Art. Die Optionen der Reihe nach:

* Sprache von Wortly und der Übersetzungen: standardmäßig automatisch. Dann sind die Texte der Erweiterung in der Sprache von NVDA. Hat die Erweiterung dafür keine Übersetzung, sind sie unter einem belarussischen Windows auf Belarussisch, sonst auf Englisch. Die Wörter werden in die Sprache von NVDA übersetzt oder, wenn die Erweiterung sie nicht hat, in die von Windows, sonst ins Ukrainische. Wenn Sie hier Ukrainisch oder Belarussisch wählen, sind sowohl die Texte als auch die Wörter in dieser Sprache. Wird Belarussisch nicht automatisch verwendet, wählen Sie es hier: NVDA selbst hat keine solche Oberfläche. Das Menü und die Namen der Befehle ändern sich nach einem Neustart von NVDA, ein offenes Fenster von Wortly nach dem erneuten Öffnen. Der Lernfortschritt hängt nicht von der Sprache ab, aber die mit F7 gespeicherten Übersetzungen gehören zu ihrer Sprache. Fragen und Ergebnisse auf Ukrainisch oder Belarussisch werden in dieser Sprache vorgelesen, auch wenn die Stimme von NVDA eine andere Sprache spricht: In den Spracheinstellungen von NVDA muss die automatische Sprachumschaltung eingeschaltet sein, was der Standard ist, und die Sprachausgabe muss die Sprache beherrschen, wie zum Beispiel eSpeak NG. Felder und Schalter liest die gewohnte Stimme vor.
* Einmal täglich nach Aktualisierungen suchen: standardmäßig eingeschaltet, siehe unten.
* Stimme der Aufnahmen: Standardmäßig wechseln sich die weibliche und die männliche Stimme ab, oder Sie wählen eine davon. Wenn ein Wort nicht mit dieser Stimme aufgenommen ist, wird eine andere Aufnahme abgespielt.
* Deutsche Stimme für Wörter ohne Aufnahmen.
* Ordner mit den Wortaufnahmen: standardmäßig `%LOCALAPPDATA%\wortly\audio`, in einer portablen Version `wortly\audio` in der Benutzerkonfiguration von NVDA. Die Aufnahmen werden nur in den Standardordner heruntergeladen: Leeren Sie das Feld, um zu ihm zurückzukehren.
* Wortaufnahmen automatisch herunterladen: ob die Erweiterung die Aufnahmen und ihre Änderungen selbst herunterlädt.
* Aufnahmen jetzt herunterladen: ein Schalter, der fehlende und geänderte Aufnahmen sofort herunterlädt.
* Stand der Aufnahmen: ein schreibgeschütztes Feld, das nennt, wann die Erweiterung zuletzt nach neuen Aufnahmen gesucht und wann sie zuletzt welche heruntergeladen hat. Wenn Sie das Herunterladen abgelehnt oder einen anderen Ordner gewählt haben, weist es darauf hin.
* Höchstzahl der neuen Wörter in einem Training: von 1 bis 20, standardmäßig 7. In der Konjugation ist es die Anzahl der neuen Formen.
* Höchstzahl der Fragen im heutigen Training: von 10 bis 200, standardmäßig 40.
* Nach einem Fehler die richtige Antwort eingeben: standardmäßig eingeschaltet. Wenn es ausgeschaltet ist, geht die Eingabetaste gleich nach der Erklärung zum nächsten Wort.
* An das Training erinnern: nie, alle 3 oder 6 Stunden, einmal täglich, alle 2 oder 3 Tage, einmal wöchentlich. Standardmäßig einmal täglich.
* Art der Erinnerung: per Sprachausgabe, wenn NVDA schweigt, oder mit einem Fenster. Standardmäßig per Sprachausgabe.

## Aktualisierungen
Einmal täglich fragt die Erweiterung bei GitHub, wo sie veröffentlicht ist, ob es eine neuere Version gibt. Wenn ja, nennt ein Fenster Ihre und die neue Version und zeigt die Änderungen. Es unterbricht nie ein Training, sondern wartet, bis das Fenster der Erweiterung geschlossen ist.

* Aktualisieren: Die neue Version wird heruntergeladen und installiert, danach fragt NVDA, ob es neu gestartet werden soll. Wenn etwas fehlschlägt, nennt eine Meldung die Adresse der Seite, von der Sie die Version selbst herunterladen können.
* Später oder Escape: Es ändert sich nichts, und die Aktualisierung wird nach der nächsten täglichen Suche erneut angeboten.

Die Anfragen, auch die zu den Aufnahmen, enthalten nur den Namen und die Version der Erweiterung, nichts über Sie, Ihr NVDA oder Ihren Lernfortschritt. Wie jede Website sieht GitHub Ihre IP-Adresse. Um die Suche auszuschalten, deaktivieren Sie in den Einstellungen das Kontrollkästchen „Einmal täglich nach Aktualisierungen suchen“.

## Änderungsprotokoll
Die Änderungen jeder Version der Erweiterung sind auf der [Seite mit den Versionen][1] im Repository der Erweiterung veröffentlicht.

## Änderungen am Quellcode der Erweiterung
Sie können dieses Repository klonen, um Wortly zu ändern.

Voraussetzungen:

* [uv](https://docs.astral.sh/uv/) - verwaltet Python und alle Entwicklungswerkzeuge der Erweiterung;
* [GNU Gettext tools](https://mlocati.github.io/articles/gettext-iconv-windows.html) (`msgfmt` und `xgettext` im `PATH`) - kompilieren die Übersetzungen und erzeugen die Vorlage der übersetzbaren Texte.

Führen Sie die folgenden Befehle im Stammordner des Repositorys aus:

1. `uv sync` - die Entwicklungsabhängigkeiten installieren;
2. `uv run prek run --all-files` - alle Codeprüfungen ausführen: Linting und Formatierung mit ruff, Typprüfung mit ty und weitere Prüfungen;
3. `uv run python -m unittest discover -s tests -v` - die Unit-Tests ausführen;
4. `uv run scons` - die Erweiterung erstellen, die erzeugte Datei `.nvda-addon` liegt danach im Stammordner des Repositorys;
5. `uv run scons pot` - die Datei `.pot` mit allen übersetzbaren Texten der Erweiterung erzeugen (optional).

### Aufbau des Codes
Die Erweiterung liegt im Ordner `addon/globalPlugins/wortly`, und die Datei `__init__.py` darin verbindet sie mit NVDA. Ein Paket funktioniert in NVDA 2026.3 mit Python 3.13 und in NVDA 2027.1 mit Python 3.15, verwenden Sie deshalb nur, was es in beiden gibt.

* `learning` - der Kern: Lernsets, Übungen, Prüfung der Antworten, Wiederholung, ein Trainingsdurchgang, das heutige Training und die Statistik. Er hängt nicht von NVDA oder wxPython ab.
* `learning/exercises` - jede Übung ist eine Klasse mit allem, was zu ihr gehört: den Wörtern, der Frage, der Prüfung der Antwort und allen ihren Texten.
* `texts` - die übrigen Texte des Trainings und die Texte über Wörter und Lernfortschritt, ebenfalls ohne NVDA und wxPython.
* `sound` - die Aufnahmen, die deutsche Stimme von Windows und die Wiedergabe.
* `windows` - die Fenster: Jedes der wichtigsten hat ein eigenes Modul, die Angebote und die Erinnerung stehen zusammen in `offers.py`; `manager.py` entscheidet, welches Fenster nach welchem geöffnet wird, `trainer.py` spricht und prüft während des Trainings.
* `background` - was die Erweiterung selbst erledigt: die Aktualisierungen, das Herunterladen der Aufnahmen und die Erinnerung.
* `configuration.py`, `storage.py`, `translation.py` - die Einstellungen, die Dateien des Benutzers und die Übersetzung der Texte.

Die Lernsets liegen im Ordner `words` im Stammordner des Repositorys, beim Erstellen werden sie in das Paket kopiert. Die Tests in `tests/unit/wortly` folgen dem Aufbau des Codes.

### Eine Übung hinzufügen
1. Erstellen Sie eine Unterklasse von `Exercise` in `learning/exercises`, in einem passenden oder in einem neuen Modul. Erforderlich sind nur `id`, `skills`, `name`, `shortName` und `getText()`. Standardmäßig wird das deutsche Wort eingegeben; alles andere, zum Beispiel die passenden Wörter, die Hinweise, den Ton oder die Prüfung, ändern Sie durch Überschreiben dessen, was in `base.py` beschrieben ist. Wenn die Antwort nicht auf Deutsch eingegeben wird, zum Beispiel in Ziffern, setzen Sie `isAnswerInGerman = False`. Importieren Sie `_` in jedem Modul mit Texten aus `translation.py`, sonst bleiben sie auf Englisch. Schreiben Sie übersetzbare Texte als Eigenschaften (`@property`), wie in den anderen Übungen: Ein Klassenattribut wird berechnet, bevor die Übersetzungen geladen sind, deshalb bleibt sein Text auf Englisch.
2. Fügen Sie sie der Liste `EXERCISES` in `learning/exercises/__init__.py` hinzu. Deren Reihenfolge gilt für das Fenster und für den Weg eines neuen Wortes. Ein neues Wort durchläuft die Übung im heutigen Training nur, wenn ihre Methode `isInPath()` es erlaubt.
3. Ändern Sie `id` und `skills` nach einer Veröffentlichung nie: Sie stehen in den Dateien der Benutzer.
4. Ergänzen Sie die Namen in `test_saved_names_are_never_changed` in `tests/unit/wortly/learning/test_exercises.py` und Tests der Übung selbst. Dieselbe Datei enthält kleine Beispiele.
5. Erzeugen Sie die Datei `.pot`, übersetzen Sie die neuen Texte in `addon/locale` und beschreiben Sie die Übung in allen Dateien `readme.md`.

Andere Module müssen nicht geändert werden.

Eine Übung fragt nur nach Wörtern aus den Lernsets: Der Lernfortschritt und die Wiederholung finden ein Wort über sein Lernset, deshalb würden Fragen, die die Übung selbst erzeugt, zum Beispiel zufällige Zahlen, nie wiederholt. Um Zahlen oder Uhrzeiten zu lernen, fügen Sie ein Lernset damit hinzu und geben Sie die Ziffern in `number` an: „47“, eine Uhrzeit „3:15“ oder einen Preis „2,50“, immer mit Cent: „34,00“. Nach solchen Wörtern fragt die Übung „Zahlen, Uhrzeiten und Preise, nach Gehör“.

### Ein Lernset hinzufügen
1. Erstellen Sie eine Datei im Ordner `words`, zum Beispiel `words/a1/garten.json`, nach dem Vorbild eines anderen Lernsets. Seine `id` ist der Pfad ohne die Endung: `a1/garten`. Der Titel wird auf Ukrainisch und Deutsch angegeben, die Übersetzungen der Wörter auf Ukrainisch. Die `id` jedes Wortes ist im Lernset eindeutig und besteht aus kleinen lateinischen Buchstaben, Ziffern, `-` und `_`.
2. Fügen Sie das Lernset in `words/index.json` hinzu: dieselben Werte für `id`, `version`, `level` und `title`, den Pfad der Datei und die Anzahl der Wörter. Die Reihenfolge ist die der Liste im Fenster.
3. Jedes Wort hat einen Beispielsatz: `de` und die Übersetzung `uk`. Steht das Wort dort in einer anderen Form, geben Sie sie in `form` an, zum Beispiel „Sprachen“ oder „fülle aus“. `also` nennt andere Wörter, die an dieselbe Stelle passen, `orders` denselben Satz mit anderer richtiger Wortstellung, der mit demselben Wort beginnt. Jede Variante in `orders` und `also` muss richtiges Deutsch sein: Die Übungen mit Sätzen akzeptieren sie. Um nach einer Präposition des Satzes zu fragen, geben Sie sie in `preposition` mit dem darauf folgenden Artikel an, zum Beispiel „auf dem“, und andere richtige Antworten in `prepositionAlso`.
4. Führen Sie die Tests aus: Sie prüfen alle Lernsets. Ein Lernset mit einem Fehler überspringt die Erweiterung und schreibt den Grund in das Protokoll von NVDA.
5. Ändern Sie die `id` eines Lernsets oder eines Wortes nach einer Veröffentlichung nie: Über sie werden der Lernfortschritt und die Aufnahmen gefunden.
6. Aktualisieren Sie die Anzahl der Lernsets und Wörter und die Liste der Themen in allen Dateien `readme.md`. Aufnahmen sind nicht erforderlich: Ohne sie wird eine deutsche Stimme von Windows verwendet.

### Eine Sprache der Übersetzungen hinzufügen
1. Erstellen Sie einen Ordner mit dem Code der Sprache, zum Beispiel `words/translations/pl`, und darin für jedes Lernset eine Datei mit demselben Pfad wie das Lernset, zum Beispiel `words/translations/pl/a1/arzt.json`. Vorbild sind die belarussischen Dateien.
2. Jede Datei enthält den Titel des Lernsets und für die `id` jedes Wortes seine `translations`, die Übersetzung des Satzes `example` und bei Bedarf weitere akzeptierte Übersetzungen `also` und eine Erläuterung `hint`. Die erste der `translations` ist die Frage, daher brauchen Wörter mit derselben ersten Übersetzung eine Erläuterung. Haben verschiedene deutsche Wörter eine andere der `translations` gemeinsam, brauchen ebenfalls alle bis auf eines eine Erläuterung, außer bei Synonymen aus `deAlso`.
3. Übersetzen Sie die Texte der Erweiterung in `addon/locale` und diese Anleitung in `addon/doc`: Die Sprache wird für die Wörter und für die Texte gewählt.
4. Tragen Sie die Sprache in die Tests `test_wordsets.py`, `test_translations.py` und `tests/wortlySupport/case.py` ein und führen Sie sie aus. Danach erscheint sie von selbst in den Einstellungen, der Code wird nicht geändert.
5. Wer später ein Wort oder ein Lernset hinzufügt, übersetzt es in alle Sprachen: Ein Lernset ohne vollständige Übersetzung wird in dieser Sprache übersprungen.

### Wortaufnahmen
Die Aufnahmen liegen im Ordner `wortly-words` neben diesem Repository und werden in der Vorabversion `audio` veröffentlicht, die immer dieselbe bleibt: Nur ihre Dateien werden ersetzt. Dafür ist [GitHub CLI](https://cli.github.com/) erforderlich.

1. `uv run python tools/publish_recordings.py` - die Aufnahmen prüfen und die neuen und geänderten Lernsets auflisten, nichts wird gesendet;
2. `uv run python tools/publish_recordings.py --publish` - sie hochladen.

Die WAV-Dateien sind die Originale. `tools/voices/compress.py` erstellt daraus MP3-Dateien im Ordner `wortly-words/mp3`, und nur diese werden veröffentlicht. Windows dekodiert sie; in den Editionen „N“ ohne Media Feature Pack wird stattdessen eine deutsche Stimme verwendet.

Neue Lernsets werden anhand ihrer Dateien `audio.json` gefunden. Die Werkzeuge, die synthetische Aufnahmen erzeugen, liegen im Ordner `tools/voices`, ihre Verwendung ist am Anfang jeder Datei beschrieben.

[1]: https://github.com/grisov/wortly/releases
