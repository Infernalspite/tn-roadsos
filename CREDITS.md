# Credits

## Data and services

| What | Used for | Terms |
| --- | --- | --- |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors | Tamil Nadu hospitals, police, fire stations, ambulance points, shops, towns, villages and areas, district boundaries, outline, roads and road numbers; map tiles | ODbL; © OpenStreetMap contributors |
| [Overpass API](https://overpass-api.de/) | Querying OpenStreetMap | Public service, light use |
| [OSRM](http://project-osrm.org/) demo server | Road times and route lines | Light, non-commercial use; no guarantee |
| [UK Highway Code, annex 7](https://www.gov.uk/guidance/the-highway-code/annex-7-first-aid-on-the-road) | The first-aid lines on the public screen, reworded and translated | © Crown copyright. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |
| The browser's speech service; Google Maps links | The **Speak** and **Directions** buttons, only when pressed | Their makers' terms |
| [YOLOX-s](https://github.com/Megvii-BaseDetection/YOLOX) model, release 0.1.1rc0, by Megvii; trained on [COCO](https://cocodataset.org/) | Finding people and vehicles in video | Apache 2.0; downloaded, not redistributed here |
| [OpenCV sample video `vtest.avi`](https://github.com/opencv/opencv/blob/4.x/samples/data/vtest.avi) | Checking the detector on ordinary footage | From the OpenCV repository (Apache 2.0). A 20-second copy, with the detector's boxes drawn and faces blurred, is in `web/src/assets/camera-demo.webm` |

## Software

| What | Used for |
| --- | --- |
| Python standard library, with SQLite | The server and database |
| [React](https://react.dev/) and React DOM (MIT), [React Router](https://reactrouter.com/) (MIT), [Zustand](https://github.com/pmndrs/zustand) (MIT) | The screens in `web/` |
| [Vite](https://vite.dev/) (MIT), [TypeScript](https://www.typescriptlang.org/) (Apache 2.0), [Tailwind CSS](https://tailwindcss.com/) (MIT) | Building and styling them |
| [Motion for React, the Framer Motion package](https://motion.dev/) (MIT) | Animation |
| [Recharts](https://recharts.org/) (MIT) | Charts in the new screens |
| [Lucide](https://lucide.dev/) (ISC) | Icons; some shapes are copied into `web/src/components/maps/glyphs.ts` for map markers |
| [Leaflet](https://leafletjs.com/) (BSD 2-Clause) and [React Leaflet](https://react-leaflet.js.org/) (**Hippocratic License 2.1**, an ethical-source licence) | Maps in the new screens |
| [Plus Jakarta Sans](https://fonts.google.com/specimen/Plus+Jakarta+Sans), [Inter](https://fonts.google.com/specimen/Inter) and [Noto Sans Tamil](https://fonts.google.com/noto/specimen/Noto+Sans+Tamil) (SIL Open Font Licence 1.1), loaded from Google Fonts | Text in the new screens; not redistributed |
| [OpenCV](https://opencv.org/) (Apache 2.0) | Reading and writing video pictures |
| [ONNX Runtime](https://onnxruntime.ai/) (MIT) | Running the model |
| [NumPy](https://numpy.org/) (BSD) | Arrays |
| [ByteTrack](https://arxiv.org/abs/2110.06864), Zhang et al. 2022 | The two-stage matching idea; our own code, no ByteTrack code copied |
| [Leaflet 1.9.4](https://leafletjs.com/) (BSD 2-Clause), loaded from unpkg | `out/map.html` |
| Microsoft Edge (headless) | Printing cards to PDF |
| [Instrument Serif](https://fonts.google.com/specimen/Instrument+Serif) and [Instrument Sans](https://fonts.google.com/specimen/Instrument+Sans) (SIL Open Font Licence 1.1), loaded from Google Fonts | Headings and text in the classic screens; not redistributed |
| Nirmala UI and Segoe UI (Windows system fonts) | Tamil text, and everything when there is no internet; not redistributed |
| Okabe–Ito colour-blind-safe colours | Map |

Card pictures, the dot map, the app icon and its symbols were drawn for this project. The screen layouts, the raised-dot map and the light editorial look follow design references the team chose (a dispatch dashboard, a video-analytics screen, a map dashboard and a landing page); no code, artwork or data from them is used. In the classic screens the charts are our own SVG and canvas code.

## Sources

The README cites these numbers. "Opened" means the page was opened and checked against what we say it says.

| # | Source | Status |
| --- | --- | --- |
| 1 | [Mathew et al. 2024, prehospital care for road-injury victims, Thrissur](https://pmc.ncbi.nlm.nih.gov/articles/PMC11563236) | Opened 25 Dec 2026 |
| 2 | [Time to reach care among road-crash victims, Puducherry](https://www.amrita.edu/?p=495035) | Opened 25 Dec 2026 |
| 3 | [Verma et al. 2017, trauma admissions, Lucknow](https://pmc.ncbi.nlm.nih.gov/articles/PMC5479072) | Opened |
| 4 | [PM RAHAT hospital guidelines](https://medicaldialogues.in/pdf_upload/2026/11/17/nmc-pm-rahat-scheme-483884.pdf) ([NMC copy](https://nmc.org.in/whats-new/download/1886)) | Opened |
| 5 | [PIB: PM RAHAT and 112, 14 February 2026](https://pib.gov.in/PressReleasePage.aspx?PRID=2228172) | Opened 25 Dec 2026 |
| 6 | [Rustagi et al. 2023, commercial drivers, Jodhpur](https://pmc.ncbi.nlm.nih.gov/articles/PMC10696313/) | Opened |
| 7 | [Pickering et al., direct versus transfer meta-analysis](https://eprints.whiterose.ac.uk/96909/3/Trauma%2520manuscript%2520to%2520J%2520Trauma%25204June2014%2520inc%2520tables%2520%2526%2520figs.pdf) | Summary only: open before quoting |
| 8 | [Jones et al., direct transport in severe head injury](https://openrepository.aut.ac.nz/items/0f269d89-bf3f-4005-9471-4b3502abba9c) | Summary only: open before quoting |
| 9 | [Ahuja et al. 2019, nearest hospital versus trauma centre, Delhi](https://pmc.ncbi.nlm.nih.gov/articles/PMC7046133) | Opened |
| 10 | [MacKenzie et al. 2006, trauma-centre care and mortality](https://pubmed.ncbi.nlm.nih.gov/16436768/) | Abstract opened 25 Dec 2026 |
| 11 | [Tranexamic acid in traumatic bleeding](https://www.emro.who.int/emhj-volume-17/volume-17-issue-9/article-00.html) | Summary only: open before quoting |
| 12 | [PIB: rules for protection of Good Samaritans, GSR 594(E), 1 October 2020](https://pib.gov.in/PressReleasePage.aspx?PRID=1660551), behind the card's police line | Opened 25 Dec 2026 |
| 13 | [NHAI/IHMCL ATMS training deck](https://ihmcl.co.in/wp-content/uploads/2024/04/ATMS_Training_PDF.pdf), cameras, incident detection and dispatch times | Text opened 25 Dec 2026 |
| 14 | [DT Next: Innuyir Kappom assistance raised to Rs 2 lakh, 25 December 2024](https://www.dtnext.in/amp/story/news/tamilnadu/financial-assistance-under-tn-govts-innuyir-kappom-scheme-increased-to-rs-2-lakh-816630) | Opened 25 Dec 2026; check for later changes |
| 15 | [UK Highway Code, annex 7: first aid on the road](https://www.gov.uk/guidance/the-highway-code/annex-7-first-aid-on-the-road) | Opened 25 Dec 2026 |

Crash figures for 2024 (36.3 deaths per 100 accidents; ages 18–45 as 66.1% of deaths) are from the hackathon theme brief.

## Licence

To be chosen by the team before publishing.
