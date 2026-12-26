# TN RoadSOS: get a crash victim to the right hospital the first time

Road Safety Innovation Challenge and Hackathon 2027, IIT Madras CoERS. Built for Tamil Nadu.

**Student prototype. Not an official notice. The medical wording has not been reviewed by a doctor.**

## 1. Theme and problem

**Theme 3: Emergency Care that Saves Crash Victims.** Road users protected: crash victims, especially two-wheeler riders, their pillions and pedestrians.

Many crash victims reach hospital in an auto-rickshaw or a car rather than an ambulance (10.3% came by ambulance in a Thrissur study [1]), so the driver picks the hospital from memory and the hospital hears nothing first. Many victims then travel again (67.7% of road-crash victims at a Puducherry tertiary hospital had been referred from another hospital [2]). A hospital being "designated" under PM RAHAT is not a promise that a neurosurgeon is there tonight [4].

## 2. Solution overview

One accident, one shared record. A bystander, a camera or a 112 caller reports it; written rules pick a hospital that can treat that injury; the control room, the ambulance and the hospital see the same incident. The full plan is in [RESQNET_Theme3_Ideation.md](RESQNET_Theme3_Ideation.md).

| Screen | Login | What it does |
| --- | --- | --- |
| Front page `/` | **None** | SOS, 108 and 112, nearest help, how it works |
| Citizen app `/app` | **None** | SOS; report by typing or speaking in Tamil, English or both; nearby hospitals, ambulance points, police, fire stations, towing, puncture shops and showrooms; help chat; track a report and add a photo, video or voice note; emergency numbers, first aid, family message; a quiz on which hospital to choose |
| Control room `/control` | Yes | Overview and live map; incidents with verify, false alarm, merge duplicates, choose an ambulance, ask another hospital and a timeline; camera analysis; hospital comparison and phone checks; analytics; night coverage; logins and audit log |
| Hospital desk `/hospital` | Yes | Incoming requests; mark as seen, accept, or "cannot take" with a reason; map of anyone coming in their own vehicle; shift check-in; history |

The screens have light and dark themes and work on a phone, a tablet and a desktop.

What is added to the usual "find the nearest hospital":

| Feature | What it does |
| --- | --- |
| Turned-away alarm | A bystander reports being sent away at the gate. Their destination changes at once; other people's only after the control room confirms it |
| Coming by auto | Someone taking the victim in their own vehicle warns the hospital: injury type, minutes away, position if the phone allows. No app to install |
| Backup door | Every answer names the next hospital too, and it stays on the phone if the signal drops |
| Call this one next | Ranks which hospital the control room should phone, by how many towns rely on it, recent accidents nearby and the age of its last check |
| Night coverage and "what if" | Switch a hospital off and see which towns lose head-injury cover |
| One crash, many reports | Reports within 250 m and 15 minutes merge; a person at the spot confirms a camera alert |

In a few web searches on 25 December 2026 we found no existing tool doing the turned-away alarm, the private-vehicle warning or the choice of which hospital to phone next. That is not proof that none exists.

| Part | In this prototype |
| --- | --- |
| Reports, merging, hospital rule, logins, database, re-routing, offline queue | Real |
| Camera detector | Real, on **recorded** video |
| 108 ambulances and their movement | **Simulated**, and labelled so on every screen |
| Hospital replies | **Simulated**: no real hospital is connected |
| Practice history for hotspots | **SYNTHETIC**, and labelled so |

## 3. How it works

```
public report ─┐                                   ┌─ simulated ambulance (life support if serious)
camera alert ──┼─► one incident ─► hospital rule ──┼─► hospital desk: accept / cannot take
112 caller ────┘   (duplicates merged)             └─► control room map, ranking, analytics
                              ▲
        phone checks and confirmed "turned away" reports change what a hospital is offered for
```

**The map** draws Tamil Nadu from the offline data, so it works with no network; OpenStreetMap street tiles are added when zoomed close in. The earlier screens (`--classic`) show it as raised dots. Every chart is counted from this system's own records.

**Which hospital** (`firstdoor/engine.py`, when one within 30 km has been checked by phone):

| Injury | Destination |
| --- | --- |
| Hard to breathe, or bleeding will not stop | Nearest checked emergency. Never bypassed |
| Head injury, not fully awake | CT and neurosurgeon on call, if at most 15 minutes farther than the nearest. Otherwise the nearest, with the capable one named as "then" |
| Broken bone, awake | Nearest checked emergency with orthopaedics |
| Not sure | Nearest checked emergency |

Anything unknown counts as "no". A check older than 30 days stops counting. The 15 minutes is an **assumption** that a doctor should set.

**Where nothing has been checked** (`firstdoor/area.py`), the map decides and every screen says "not checked by phone": the nearest hospital, leaving out places whose names mark them as eye, dental, maternity, chest and other specialist places, clinics and labs. For a head injury or broken bone, a medical college or district hospital is preferred if it is at most 15 minutes farther.

**Suitability score** (control room): travel time 50, capability 30, confirmed receiving 10, recency of check 10. It orders the alternatives only; it never overrides the rule.

**Typed or spoken reports** (`firstdoor/understand.py`) are read by written rules: place, number hurt, vehicles and warning signs. The person sees what was understood and sends it; nothing is sent from a guess. The help chat is keyword rules too, not a language model.

**Camera detector** (`firstdoor/detect/`). YOLOX-s finds people and vehicles; our own two-stage tracker follows them. A *possible* crash is a track that slows or swerves sharply and then stays still, with two vehicles meeting or a person lying beside a two-wheeler. It never sends anything: a person confirms, watching a short clip with heads and plates blurred roughly. No confidence percentage is shown, because we have no measured one.

**Security.** Passwords are stored as salted PBKDF2 hashes; no password is built in. Sessions use HttpOnly, SameSite=Strict cookies. A reporter can read only their own report, with a secret token. Public actions are rate-limited. District controllers see only their district, hospital operators only their hospital. Family phone numbers stay on the person's phone.

## 4. Setup and run

Python 3.10 or newer. The server needs nothing installed, except for the camera detector (below), and the Tamil Nadu map is in the repository. The screens are a React app in `web/`; building it needs Node 20.19 or newer (or 22.12 or newer). The submission ZIP already holds the built screens in `web/dist`.

```powershell
cd web
npm ci
npm run build
cd ..
python run.py live
```

Without a build, or with `python run.py live --classic`, the server shows the earlier plain HTML screens, which need no Node. To work on the screens, keep `python run.py live` running and use `npm run dev` in `web/`.

| Page | For |
| --- | --- |
| <http://127.0.0.1:8000/> | Front page and citizen app |
| <http://127.0.0.1:8000/control> | Control room |
| <http://127.0.0.1:8000/hospital> | Hospital desk |

**First login.** The first run makes a state-controller login and writes it to `out/live/first_login.txt` (never committed or zipped). Add more in the control room under **Admin**, or:

```powershell
python run.py user --name asha --role dispatcher
```

Roles are `state`, `district` (add `--district Chennai`), `dispatcher` and `hospital` (add `--hospital osm-node-123`).

**A two-minute walk through:** open the citizen app, set your location, press **SOS**, then **Send now**; in another tab sign in to the control room and watch it arrive; open `/hospital` (the control login can use it too) and press **Cannot take**; back on the tracker the destination has changed.

**What leaves the computer.** Road times ask the public OSRM server, sending the crash spot and hospital coordinates; `--offline` uses straight-line estimates and sends nothing. The **Speak** button uses the browser's speech service, which may send audio to its maker. **Directions** opens Google Maps when pressed. The screens also load fonts from Google Fonts and, when a map is zoomed in, street tiles from OpenStreetMap; both services see the device's internet address, and the tile requests show which area is being viewed. `--offline` does not stop these two.

**Phones.** Put the phone and laptop on one hotspot, add `--lan`, and open the printed address. This is plain http: passwords travel unencrypted, so use only a network you control, never the internet. A phone browser also withholds location and offline caching from a page that is not https, so tap the map or pick a town.

**Other commands.** `python run.py region` refreshes the map from OpenStreetMap (20 to 40 MB). `--state <folder>` keeps a run's data elsewhere. `python run.py zip` builds the submission ZIP; build `web/` first so the ZIP holds the new screens.

**A public demo on Vercel.** `deploy/bundle.py` copies the server, the built screens and the map into `out/vercel`, and nothing else from this folder:

```powershell
npm --prefix web run build
python deploy/bundle.py
npx vercel@latest deploy --prod --cwd out/vercel
```

It is at <https://tn-roadsos.vercel.app>. Every screen there says that no ambulance will come. A push to GitHub does not update it (`vercel.json` turns that off, because the repository root is not what runs there): use the three commands above.

**Made for the public screens.** Vercel runs several copies of the server when requests arrive together, each with its own temporary database, so a report made on one is unknown to the next. SOS still answers with a hospital, and the phone keeps that answer, and the control room and hospital desk may not show it: show that flow from a laptop. Staff can sign in with the demo accounts `deploy/bundle.py` copies from `out/demo` (password hashes only, never in git), or with a `ROADSOS_CONTROL_PASSWORD` environment variable on the project. There is no camera analysis, and an upload over 4.5 MB is refused.

```powershell
python -m unittest
```

### Camera detector

Needs about 130 MB of downloads (NumPy, ONNX Runtime, OpenCV and the model).

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements-detector.txt
```

```powershell
curl.exe -L --create-dirs -o models/yolox_s.onnx https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx
```

```powershell
curl.exe -L --create-dirs -o videos/vtest.avi https://raw.githubusercontent.com/opencv/opencv/4.x/samples/data/vtest.avi
```

```powershell
.venv\Scripts\python run.py live
```

Then **Cameras → Start** in the control room. Until then the screen plays a recorded run, made by `python deploy/record_camera.py`. Beside the picture: what is in view, where things have been, how fast they moved (in body-lengths per second, since one camera view cannot give km/h), the busiest parts of the picture, the types seen and how long each stood still. A camera within 2 km of an accident starts by itself on the dashboard; the switch there turns that off. To use your own footage, put it in `videos/` and name it in the `video` column of `data/tamilnadu/cameras.csv`. The practice camera's position is made up. `.venv\Scripts\python run.py evaluate` measures the detector on clips listed in `videos/clips.csv` (`file,crash_at,split`).

### The card and survey study

The printed-card and driver-survey tools remain, on a made-up sample town (**SYNTHETIC**):

```powershell
python run.py all --data data/sample
```

For a real area, copy `config.example.json` to `config.json`, set the centre and radius, then use `fetch` (hospitals and a phone sheet), `times`, `build` (cards and survey page), `score` and `validate`. `export-public` writes hospitals as A, B, C.

## 5. Data or components

| Data | Source | In this repository |
| --- | --- | --- |
| Hospitals, police, fire stations, ambulance points, shops, towns, villages and areas, district boundaries, outline, main roads and road numbers | OpenStreetMap through the Overpass API, fetched 25 December 2026 | `data/tamilnadu/` |
| Hospital capability | Phone checks, dated, typed into the control room or hospital desk | `out/live/roadsos.db` (none yet) |
| Road times | OSRM demo server; straight-line km × 1.4 ÷ 25 km/h otherwise (**assumption**) | fetched when needed |
| Ambulances | **Simulated**: 150 units at government hospitals, a quarter or so marked life support. Real 108 positions are not public | `data/tamilnadu/ambulances.csv` |
| First-aid lines | UK Highway Code, annex 7 [15], Open Government Licence v3.0 | `strings/` |
| Free treatment scheme, emergency numbers | [DT Next, 25 December 2024](https://www.dtnext.in/amp/story/news/tamilnadu/financial-assistance-under-tn-govts-innuyir-kappom-scheme-increased-to-rs-2-lakh-816630); check before real use | `strings/` |
| Detection model | YOLOX-s, trained by Megvii on COCO; we trained nothing | downloaded, not included |
| Test video | OpenCV `vtest.avi` (pedestrians) | downloaded, not included |

The database holds `users`, `hospitals`, `police_stations`, `fire_stations`, `ambulances`, `cctv_cameras`, `capability_checks`, `accidents`, `incident_reports`, `hospital_responses`, `dispatch_records`, `drill_answers` and `audit`.

Cost: the software is free and runs on one ordinary laptop. A real service would also need HTTPS hosting, camera access agreements and data-sharing with 112 and hospitals, none of which is costed.

## 6. Results

### Software tests

`python -m unittest`: 300 tests on made-up cases with known answers, covering the hospital rule, merging, priority, turned-away and re-routing, logins and what each role may see, the report parser, offline behaviour on the server side, the map data, the detector's logic and its counts, and the ZIP leak check. Four need the detector libraries and are skipped without them. They show the code does what we wrote down. They do **not** show the rule is medically right or that the detector finds real crashes.

### Tried in a desktop browser, 26 December 2026

The React screens, against a local server with a throwaway database: SOS to hospital acceptance; a typed Tanglish report; the injury questions, coming by auto, "turned away" and adding a photo; the demo OTP and the quiz; control-room sign-in, a camera alert confirmed and another marked false, merging two reports, choosing an ambulance, asking another hospital, a phone check, coverage, analytics and admin; seen, accept, "cannot take" and restore at the hospital desk; light and dark, Tamil, and phone and tablet widths. With the server switched off: the home, help and nearby screens reopened, SOS kept the report, and it was sent when the server came back. Offline use was tested in headless Microsoft Edge on the same laptop.

**Not tried:** a real phone, voice input, a phone camera, live location, Firefox or Safari, a screen reader.

### Detector, as far as it has been run

| What | Result |
| --- | --- |
| False alarms on ordinary footage (OpenCV `vtest.avi`: a walkway with people, by day) | 0 in 1.3 minutes. Far too little footage, and almost no vehicles, to say anything about traffic |
| Crashes caught, delay to alert | **not tested**: no crash footage |
| Speed on a laptop (Ryzen 7 7445HS, CPU only) | about 3 frames a second while other heavy jobs ran; not yet measured on an idle machine |
| Night, rain, glare, rural roads, Indian traffic | **not tested** |

### Field results

**None collected.** No hospital has been phoned, no driver surveyed, no ride timed.

### Where it fails, or could

- **No hospital is phone-checked yet.** Every destination shown today comes from OpenStreetMap names and tags, which can be missing, closed or wrong. Many listings have no phone number. OpenStreetMap lists only two ambulance points in Tamil Nadu.
- **The detector has never seen a real crash in our tests.** It needs a fixed camera, has no auto-rickshaw class, and can miss or falsely raise alerts in dense traffic.
- **The counts on the coverage screen are estimates** from map tags and an assumed road speed, not findings.
- **The typed-report reader matches words.** It will miss spellings and phrases it does not know, and can pick the wrong place where names repeat.
- **Anyone can send a public report.** Rate limits and the control room's "set aside as false" are the only defence.
- **A public report and its ambulance are not held for a person to verify**; a camera alert is.
- **Recordings and photos are raw**: faces, voices and plates are not hidden. They stay on the computer until the practice data is cleared. Do not record real people without consent.
- **The Tamil wording is unchecked** by a native speaker, and no doctor has reviewed the rule or the first-aid lines.
- **Road times assume a car and no traffic.**
- **Not built:** live government or hospital feeds, camera-to-camera tracking, a QR medical profile, live traffic or weather risk, machine-learned risk prediction.
- **Going farther for a head injury is not proven to help in every case** ([7], [8]); the extra minutes are capped for that reason.

## 7. Demo and pitch links

- Demo video: to be added
- Pitch deck: to be added

## 8. Team

**AXORA:** Adithyan J (team leader), Taarunya Giriraj, S J Karneeshwar, Pradnya Sundar.

Credits and sources: [CREDITS.md](CREDITS.md).

[1] [Mathew et al. 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11563236) · [2] [Puducherry study](https://www.amrita.edu/?p=495035) · [4], [7], [8], [15]: numbered sources in [CREDITS.md](CREDITS.md)
