# TN RoadSOS: from a roadside report to a hospital that can treat the injury

Idea submission (Card 01). Team: AXORA. Members: Adithyan J (team leader), Taarunya Giriraj, S J Karneeshwar, Pradnya Sundar.

## 1. Theme

Theme 3: Emergency Care that Saves Crash Victims. Road users protected: road-crash victims, especially two-wheeler riders, their pillions and pedestrians.

## 2. Problem definition

A crash has to be noticed, reported and then taken to the right place. Cameras and helplines work on the first two, but a nearby or "designated" hospital may not be able to treat a head injury tonight, and someone carrying a victim in an auto gives the hospital no warning. At a Puducherry tertiary hospital, 67.7% of road-crash victims had been referred from another hospital.

## 3. Road users and place

Who: riders, pillions, pedestrians and passengers injured in crashes; people aged 18 to 45 were 66.1% of road deaths in 2024. Where: roads across Tamil Nadu, with or without cameras. When: any hour, with hospital capability checked separately for day and night.

## 4. Proposed solution

One accident, one shared record. A bystander (no login or app to install), a camera or a 112 caller reports it; a message typed or spoken in Tamil, English or a mix is read for the place and the warning signs. Written rules pick a hospital by injury type, from dated phone checks or, where there are none, from the OpenStreetMap listing marked as not checked, and name a backup. The hospital accepts, or says it cannot and the route moves on. A control room sees every accident on a live map; reports of the same crash merge; a person confirms camera alerts; the nearest free ambulance is assigned. With no network the report is kept on the phone and sent later. Ambulances and hospital replies are simulated in the proof of concept.

## 5. Novelty

NHAI's highway standard already provides for camera-based incident detection and ambulance dispatch. What is new here:

- Turned-away alarm: a report from the hospital gate changes where that victim is sent and, once the control room confirms it, where others are sent.
- A warning from a private vehicle: injury type, minutes away and position reach the hospital, with no app.
- Hospital capability as a dated fact that expires; anything unknown counts as "no".
- "Call this one next": which hospital the control room should phone first to keep those facts fresh.
- Night coverage "what if": which towns lose head-injury cover when one hospital cannot take patients.

We found no existing tool doing the first, second or fourth in a few web searches on 25 December 2026; that is not proof none exists.

## 6. Road safety impact

Outcome: more victims go first to a hospital that can treat them, so fewer second journeys and less time to a CT scan and surgery for head injuries.

Measured by: First-Door Accuracy (the share of answers naming a hospital that can treat the injury), from a driver survey and the built-in quiz, before and after; in a pilot, the share arriving without referral, time from report to hospital acceptance and time from injury to CT; for the camera, crashes caught and false alarms per hour. Target, not a result: 80% First-Door Accuracy.

Why it matters: in a US study of 5,191 injured adults, one-year mortality was 25% lower with trauma-centre care. This is published evidence, not our result, and we claim no number of lives saved.

## 7. Evidence

- 36.3 deaths per 100 accidents in 2024, up from 21.6 in 2005 (hackathon theme brief).
- Thrissur: of 920 road-injury victims, 10.3% came by ambulance. [Mathew et al., 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11563236)
- Puducherry: 424 of 626 road-crash victims had been referred from another hospital. [Study page](https://www.amrita.edu/?p=495035)
- NHAI training deck: a phone report can take 6 to 8 minutes to get a vehicle moving, against 1 minute with a camera. [NHAI/IHMCL](https://ihmcl.co.in/wp-content/uploads/2024/04/ATMS_Training_PDF.pdf)
- PM RAHAT: neurosurgery is not a required speciality for new PM RAHAT-only empanelment. [Guidelines](https://medicaldialogues.in/pdf_upload/2026/11/17/nmc-pm-rahat-scheme-483884.pdf)
- US trauma-centre study. [MacKenzie et al., 2006](https://pubmed.ncbi.nlm.nih.gov/16436768/)

## 8. Feasibility

Who deploys: the District Road Safety Committee with the police control room and hospitals. Rough cost (estimate): about two volunteer-hours a month to re-check 30 hospitals; free software on an ordinary computer. A live service also needs https hosting, camera permission and data sharing with 112 and hospitals, which are not costed. First step: a three-month pilot in one police-station area.

Current stage: working proof of concept on OpenStreetMap data for Tamil Nadu, with a public screen, control room, hospital desk, offline queue and a camera detector run on recorded video. No hospital has been checked by phone. The detector has not been tested on crash footage, so no accuracy is claimed. The medical wording has not been reviewed by a doctor, nor the Tamil text by a native speaker. No field data has been collected.
