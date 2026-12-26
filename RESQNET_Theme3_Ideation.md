# TN RoadSOS: road accident response for Tamil Nadu

**Road Safety Hackathon 2027 (IIT Madras CoERS), Theme 3: Emergency Care that Saves Crash Victims.**
**Road users protected:** crash victims, especially two-wheeler riders, their pillions and pedestrians.
**Deadline:** 26 December 2026, 11:59 PM IST.

*This is the plan. What is actually built, and how it was checked, is in [README.md](README.md). Nothing here is a field result.*

## 1. One sentence

An accident should not have to wait for someone to work out what to do next: TN RoadSOS joins the report, the right hospital, the ambulance and the control room into one incident that everyone sees.

## 2. Problem

A crash has to be noticed, reported and taken to the right place. Cameras and helplines work on the first two. But "nearest" is often the wrong door: at a Puducherry tertiary hospital, 67.7% of road-crash victims had been referred from another hospital [1]. Many victims are not carried by ambulance at all: 10.3% came by ambulance in a Thrissur study [2], so the hospital hears nothing before they arrive.

## 3. Two dashboards, one shared record

| | Citizen | Control room | Hospital desk |
|---|---|---|---|
| Who | Anyone, **no login** | Signed-in staff (state, district, dispatcher) | Signed-in hospital operator |
| Sees | Help nearby, only their own report | Every accident, every hospital, cameras, ambulances, analytics | Only requests sent to that hospital |
| Does | SOS, report, answer questions, say they are coming, say they were turned away | Verify, dispatch, ask hospitals, record phone checks | Accept, cannot take, confirm tonight's capability |

```
 citizen report ─┐                          ┌─ ambulance (simulated fleet)
 camera alert ───┼─► one incident ─► rule ──┼─► hospital desk: accept / cannot take
 112 caller ─────┘   (duplicates merged)    └─► control room map, timeline, analytics
                          ▲
       phone checks and "turned away" reports update what each hospital can do
```

## 4. Citizen dashboard

1. Map of Tamil Nadu: hospitals (red: medical college or district; blue: other; green: phone-checked), ambulance points (orange), police (purple), fire (yellow), towing, puncture and showrooms.
2. Hospital cards: name, address, distance, time, phone, what is checked and when.
3. **One-touch SOS:** takes the location, opens the incident, offers 108 and 112 calls.
4. **Say or type what happened** in Tamil, English or a mix ("Guindy bridge pakkathula accident, rendu per injured"): place, number hurt and signs are picked out, and the person confirms them.
5. Report with photo, video or voice note.
6. Three questions that give the injury type.
7. The right hospital, the reason, and the **backup door** if it cannot take them.
8. Track the report: hospital's answer and the ambulance.
9. Tell family by SMS, with a map link. Nothing about them is stored.
10. Help chat in Tamil and English (written rules, not a language model).
11. Basic first-aid lines from the UK Highway Code [3], marked as not reviewed by a doctor.
12. **Works on a bad network:** page and hospital list cached, reports queued, SMS and call fallback.

## 5. Control room

1. Live accident map coloured by priority and state; filters by district, priority, source, status and road.
2. Incident panel: reports and recordings, evidence, road name, recommended hospital, ranked alternatives with the score shown, ambulance, timeline.
3. CCTV: the detector flags a possible crash with a 5-second blurred clip; a person confirms or rejects. It shows what it saw, **not an invented confidence percentage**. Beside the picture: counts in view, where things have been, speed in body-lengths per second and how long each stood.
4. Duplicate merging: camera and citizen reports of the same spot and time become one incident with several sources.
5. Readiness handshake: accepted, waiting, unable, per hospital.
6. Ambulance choice by time and, for high priority, life-support type; progress shown (**simulated**).
7. Hotspots and response times from recorded incidents only. Practice history is marked SYNTHETIC.
8. Roles: state controller, district controller, dispatcher, hospital operator. Audit log.

## 6. What we add beyond the original concept

| # | Feature | What it does | Closest thing we found |
|---|---|---|---|
| N1 | **Turned-away alarm** | A bystander or crew taps "they sent us away". The control room confirms it and that hospital stops being offered for that need until someone rechecks | A Japanese app shares acceptance status between ambulance crews [4]. We found no bystander report that changes routing |
| N2 | **Coming by auto** | Someone taking the victim in their own vehicle sends the hospital a heads-up with injury type, ETA and live position. No app install | Pre-alerts exist for ambulance crews [5]. We found none for private vehicles |
| N3 | **Backup door** | Every recommendation carries the next hospital, saved on the phone for when the signal drops | Route planners offer alternatives; this one is chosen by capability |
| N4 | **Call this one next** | Ranks which hospital the control room should phone, by how many places depend on it and how old its check is | We found no tool that chooses which record to verify |
| N5 | **Night blind spots and "what if"** | Map of where head-injury care is far, day against night; take a hospital out and see which towns lose cover | CT-downtime procedures exist [6]; we found no map of who loses cover |
| N6 | **30-second wrong-door drill** | A public quiz: where would you take them? Measures First-Door Accuracy from anonymous answers | A study of drivers' post-crash knowledge; we found no destination quiz |

"We found none" means a few web searches on 25 December 2026, not proof that nothing exists.

## 7. Rules that decide things

- **Breathing or bleeding never goes past the nearest emergency.** Head injuries go farther only within 15 minutes (assumption) for CT and a neurosurgeon.
- A capability counts only if phone-checked within 30 days. With no checked hospital near, the map's listing is used and every screen says **not checked by phone**.
- **Suitability score** (shown, and used only to order alternatives): travel time 50, capability 30, confirmed receiving 10, how recently checked 10.
- **Priority:** high for breathing, bleeding, head injury, a person down, or 3 or more hurt; medium for a broken bone or not sure.
- **Same incident:** within 250 m and 15 minutes (assumptions).

## 8. Real, simulated, not built

| Real | Simulated, and labelled so | Not built, and why |
|---|---|---|
| Reports, merging, hospital rule, map data, logins, database, detector on recorded video, chat, offline cache, road times when online | 108 ambulances and their movement; hospital replies until a hospital operator signs in; practice camera position; practice history | Live government or hospital feeds (need permission); camera-to-camera tracking (privacy, one camera); QR medical profile (personal medical data); live traffic and weather risk (no free validated feed); machine-learned risk prediction (no accident history, so it would be invented); LLM chatbot (needs a paid service) |

## 9. Technology

Python standard library with **SQLite** for the server; **React** screens with a map drawn from offline OpenStreetMap data (the earlier plain HTML screens remain); OSRM for road times; YOLOX (Apache-2.0) for the detector. The original concept also proposed FastAPI and PostgreSQL with PostGIS; we keep the server free of installs so a reviewer can run it, and do the distance queries in Python.

Tables: `users`, `hospitals`, `police_stations`, `fire_stations`, `ambulances`, `cctv_cameras`, `capability_checks`, `accidents`, `incident_reports`, `hospital_responses`, `dispatch_records`, `drill_answers`, `audit`. Emergency contacts are deliberately not on the server: they stay on the person's phone.

## 10. Fit with the 2027 guidelines

| Guideline | How |
|---|---|
| Stays in one theme | Theme 3: detection, alerts, ambulance routing, first-responder tools, trauma-care readiness |
| Plausibly reduces deaths or injury | Fewer wrong first doors and earlier warning to the hospital (not yet measured) |
| Original work, sources credited | [CREDITS.md](CREDITS.md) |
| Honest results, say where it fails | No invented scores; README lists what was not tested |
| Demonstrable | Everything shown runs from the repository |
| Real world | District control room runs it; needs a computer, monthly calls, camera permission |

The original concept text quotes the **2026** RoadSoS brief (seven slides, chatbot focus, May 2026 dates). That edition is closed; we follow the 2027 rules in [the organisers' page](https://coers.iitm.ac.in/road-safety-hackathon-2027/).

## 11. Impact, measured how

Targets, not results: time to find a suitable hospital; First-Door Accuracy before and after; time from report to hospital acceptance; detector precision, recall and false alarms on test clips; duplicates correctly merged.

## 12. Deploy and cost

District Road Safety Committee with the police control room and hospitals. One ordinary computer, existing cameras with permission, about two volunteer-hours a month of phone checks for 30 hospitals (estimate). A real service needs HTTPS, hosting and a data agreement; none of that is costed.

## Sources

1. [Road-crash victims, Puducherry](https://www.amrita.edu/?p=495035)
2. [Mathew et al. 2024, Thrissur](https://pmc.ncbi.nlm.nih.gov/articles/PMC11563236)
3. [UK Highway Code, annex 7: first aid on the road](https://www.gov.uk/guidance/the-highway-code/annex-7-first-aid-on-the-road) (opened 25 December 2026; Open Government Licence v3.0)
4. [Smartphone app and hospital acceptance, Japan](https://pubmed.ncbi.nlm.nih.gov/28893725/) (search summary)
5. [Ambulance pre-alert handover, NHS Scotland](https://rightdecisions.scot.nhs.uk/south-east-scotland-major-trauma-guidelines/hospital-pre-alert-handover)
6. [CT scanners inoperable: trauma procedure](https://trauma.pemcincinnati.com/wp-content/uploads/2024/10/CT-Scanners-Inoperable-8.24.pdf) (search summary)
7. [PM RAHAT hospital guidelines](https://medicaldialogues.in/pdf_upload/2026/11/17/nmc-pm-rahat-scheme-483884.pdf): neurosurgery is not required for new PM RAHAT-only empanelment
8. [NHAI/IHMCL ATMS training deck](https://ihmcl.co.in/wp-content/uploads/2024/04/ATMS_Training_PDF.pdf): highway cameras already aim to detect accidents, so detection alone is not new
