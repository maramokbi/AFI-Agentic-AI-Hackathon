# P4 - Services vocaux de Dalila

## Services et environnements

Le code separe l'API STT/relais TTS et le moteur TTS. Sur la machine inspectee,
les dependances sont reparties entre `.venv` (STT) et `tts-pocket` (TTS).
Les deux manifestes P4 listent les versions directes observees ; leurs dependances
transitives ne sont pas verrouillees et ne constituent pas un lock complet.

Prerequis observe : Python 3.11.9. Depuis la racine du depot, ouvrir deux
terminaux PowerShell et demarrer les services :

```powershell
# Terminal 1 - API STT, widget et relais TTS
.\.venv\Scripts\python.exe -m uvicorn produit.api:app --host 127.0.0.1 --port 8000

# Terminal 2 - moteur Pocket TTS
.\tts-pocket\Scripts\python.exe -m uvicorn produit.tts_api:app --host 127.0.0.1 --port 8001
```

Puis ouvrir `http://127.0.0.1:8000/`. Verifier `GET /health` sur les ports
8000 et 8001. Les endpoints exposes sont `POST /stt` sur le port 8000,
`POST /tts` sur les ports 8000 (relais) et 8001 (moteur). Cette procedure decrit
les environnements presents sur le poste ; elle ne garantit pas que les poids des
modeles soient deja en cache. Le premier chargement peut prendre du temps ou
necessiter un acces au depot du modele.

Ne pas lancer les deux serveurs avec le meme environnement : `.venv` ne contient
pas Pocket TTS dans l'installation inspectee et `tts-pocket` ne contient pas
Faster-Whisper.

## Dependances

Les installations neuves peuvent utiliser `requirements-p4-stt.txt` et
`requirements-p4-tts.txt` dans deux environnements Python 3.11 separes. Les
versions transitives et les bibliotheques CUDA ne sont pas verrouillees ; noter
le materiel, les versions installees et le resultat de `/health` avec chaque
benchmark.

## Benchmark TTS

Le corpus synthetique `benchmarks/tts_cases.csv` couvre des phrases francaises
et anglaises, dont des chiffres et un nom de zone. Depuis la racine :

```powershell
.\tts-pocket\Scripts\python.exe -m produit.evaluate_tts
```

Le script ecrit `produit/benchmarks/tts_results.csv`. Il mesure le temps de
synthese, la duree et les proprietes du WAV, ainsi que le rapport duree audio /
temps de generation. Le premier appel de chaque langue inclut le chargement de
cette langue ; comparer separement cette ligne des appels chauds. Une ligne
`status=error` est un echec, pas un resultat a ignorer.

Ce benchmark ne mesure pas la qualite de prononciation. Pour chaque WAV, faire
une ecoute et consigner separement : intelligibilite, prononciation des nombres,
noms propres/zones, langue percue et artefacts. Le corpus est provisoire ; P4
peut y ajouter des cas approuves par l'equipe.

## Benchmark STT

`produit/evaluate_stt.py` attend des audios locaux dans `produit/audio_tests/`
et `reference_sentences.csv` avec les colonnes `file`, `lang`,
`expected_stt_lang`, `expected_text`. Enregistrer les audios et leurs references
annotees avant d'executer le script avec `.venv`. WER/CER, langue detectee et
temps de transcription restent non mesures tant que ce corpus n'a pas ete
constitue et evalue. Les enregistrements sont exclus de Git par `.gitignore` ;
partager les mesures agregees sans publier de voix ou donnees personnelles.
