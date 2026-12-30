# Mistral 5 Nano op vier GB10’s — vergelijking met de eerdere praktijkproef

27 december 2026. De twee profielen zijn na elkaar uitgevoerd op vier gereserveerde GB10’s in tensorparallelle modus. De gemengde contexten bevatten tekst uit openbare contracten (CUAD, The Atticus Project, CC BY 4.0, https://creativecommons.org/licenses/by/4.0/), Project Gutenberg, RFC’s en broncode. De afzonderlijke repositoryproef gebruikt 81 volledige geselecteerde bestanden uit CPython 3.12.8 en Django 5.1.4. De volledige repositories passen niet in het venster. Zie sources.json voor de bronlocaties en hashes.

## Hoe de vergelijking te lezen

- summary.csv vergelijkt de twee profielen met de eerdere nulmeting. short.csv en long.csv bevatten de resultaten per vraag. comparison.csv geeft een overzicht op casusniveau, anchors.csv toont de verwachte bronregels. cold.csv bevat de tijd tot het eerste token van een bevestigingsvraag na cache-reset. Alle tijden zijn seconden op rank 0. De vier ranks vormen samen één model.
- De 21 korte vragen per lengte noemen het doelbestand. Correct betekent de exacte gevraagde waarde met een letterlijke bron of de juiste onthouding. De langere analyses gebruiken vooraf bepaalde deelvragen en bestandspaden. De 1M-score over lange rapporten omvat vier gemengde vragen en twee repositoryvragen. De uitgebreidere Django-proef staat afzonderlijk in long.csv.
- Per standaardrapport zijn er zes inhoudelijke zoekpatronen met referentieregels. found betekent dat die regel in de verzamelde passages staat. links vereist daarnaast dat een overeenkomstig patroon en de broncode van de juiste passage in dezelfde alinea staan. Een gekoppeld controlepunt bewijst geen feitelijke juistheid. Parafrases kunnen worden gemist en herhalingen kunnen de kans op een match vergroten. Deze ontwikkelset is eerder gebruikt bij de optimalisatie. De afzonderlijke bijdragen van drie wijzigingen zijn niet geïsoleerd.
- De opbouw bestaat uit drie hoofdstukken met begrensde woordbudgetten, of zes bij deep. Maximaal drie rondes per hoofdstuk. Bij onvoldoende bewijs wordt opnieuw binnen het aangewezen bestand gezocht. Iedere opgenomen tekstregel krijgt een aparte controle door hetzelfde model met een aangewezen tekstfragment. De beoordelaar kan fouten maken en is niet onafhankelijk. De uitvoer is experimenteel en geen juridisch advies.
- in_range betreft het totale aantal woorden geteld via witruimte inclusief verwijzingen. all_chapters vereist dat ook ieder deel zijn grenzen haalt. review betekent dat een deel of het geheel onder de norm bleef. Te korte teksten blijven in de vergelijking. Niet elke gegenereerde zin voegt nieuwe informatie toe.
- De snelheid is op twee manieren gemeten. Bij de oude proef is old_seconds de tijd van het ene engineverzoek tot de laatste token. Bij de nieuwe proef omvat seconds de zoek-, generatie- en verificatierondes van de pipeline, exclusief het vooraf inlezen van de documenten en het opbouwen van de eerste index. De eerste token van de eerste modelaanroep is geen gecontroleerd eindantwoord. De cache voor 1M bij Precision was door eerdere proeven warmer. De korte tijden zijn daarom niet rechtstreeks vergelijkbaar.
- De eerste twee ontwikkelpogingen met Precision hadden problemen met uitvoerformaat en regelafbrekingen. De volgende versie gaf onvolledige hoofdstukken bij broncodes. Het uiteindelijke proces schrijft per deelvraag en koppelt de bron na controle. De definitieve korte Precision-antwoorden zijn behouden toen voor de lange antwoorden die stap werd aangepast. De korte code is gelijk. De bijgevoegde modules vormen de uiteindelijke doorlopende proef. De detailbestanden bevatten de gemeten aanroepen, bronlocaties en uitspraken van de beoordelaar.
- Voor reproductie moeten dezelfde externe vier-rank ARM64-launcher, vLLM-runtime, het model, EXPECTED_HOST en EXPECTED_UUID beschikbaar zijn. Maak met src/build_inputs.py de invoer in work/real. Plaats real.gz en code.gz met de vertrouwde src-modules in /input. Kies per profiel het enginebestand, mount de gewichten op /model en een lege /out per rank. Controleer done0 tot en met done3 op nul en sluit af met /input/finish. Bewaar de ruwe uitvoer in RESULT/1/0 tot en met RESULT/1/3 voor Precision en RESULT/2/0 tot en met RESULT/2/3 voor Speed. Voer python src/compare.py baseline.json RESULT uit op deze ruwe uitvoer. De meegeleverde details hebben ingekorte bronkaarten. rank-checks.json bevat de controlehashes voor alle ranks.

## Uitkomsten

| Maat bij 1M | Precision oud → nieuw | Speed oud → nieuw |
|---|---:|---:|
| Exacte korte antwoorden | 18 → 20 van 21 | 19 → 19 van 21 |
| Referentieregels in de selectie | 31 → 36 van 36 | 31 → 35 van 36 |
| Gekoppelde controlepunten | 27 → 29 van 36 | 27 → 28 van 36 |
| Totaal 850–1.100 woorden | 0 → 2 van 6 | 0 → 4 van 6 |
| Mediane tijd lange analyse | 55,59 → 202,71 s | 24,31 → 118,75 s |

Bij 262.144 tokens bleef de korte score voor beide profielen 20/21. De koppeling ging van 15/24 naar 23/24 voor Precision en 22/24 voor Speed. Beide haalden daar 3/4 voor het totale woordbudget.

De beide contractmemo’s bij 1M hebben 6/6 gekoppelde punten en verwijzen correct naar de passage met New York in artikel 18.3. Er staat ook herhaling in de memo’s. Alleen dit rapport haalde bij beide profielen alle hoofdstukbudgetten op 1M. Bij CPython daalt de score van 6/6 naar 4/6 en 3/6. Bij Speed bleef het tweede hoofdstuk leeg na negen UNKNOWN-antwoorden. De extra Django-proef leverde 799 woorden bij Precision en 1.250 bij Speed, beide onder de gevraagde 2.200–2.800 woorden.

De volledige verificatie heeft op deze set de duidelijkste meerwaarde bij de contractvragen. Voor repositorywerk is een vergelijking met de oorspronkelijke bronbestanden nodig. De code is gelezen, niet uitgevoerd. Dit experiment rechtvaardigt geen automatische ingebruikname voor alle taken.
