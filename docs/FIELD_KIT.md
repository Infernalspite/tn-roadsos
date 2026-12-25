# First Door: field kit

Work that people do, not code. **You can start sections 1–3 before anything is built.**

## 1. List the hospitals

1. Search the PM-JAY portal (`hospitals.pmjay.gov.in`, filter by state, district and speciality) and hospital websites. Add any you know from local knowledge.
2. One row each in `data/hospitals.csv`, ids `H01`, `H02`, and so on. Include small and private ones that people actually go to.
3. Get latitude and longitude from openstreetmap.org (right-click, "Show address").

## 2. Phone each hospital

Ask for the casualty or emergency desk.

> "Hello, I'm a student mapping emergency care for road crash victims. It takes two minutes. Is your emergency department open right now, and through the night? Is the CT scanner working today? At night? Is a neurosurgeon on call tonight? An orthopaedic surgeon? A general surgeon? Do you have blood storage?"

- In the running app, type the answers on the control room's **Hospitals** tab: it also lists whom to phone next.
- Write `yes`, `no` or `unknown`. Never guess. "I think so" is `unknown`.
- Fill `checked_by` (initials) and `checked_on`.
- Call five of them again at night and note any answer that changed.
- If they are busy with a patient, hang up and try later. Emergency desks come first.

## 3. Driver survey

**Stands:** 4–6, including one on the edge of town. Add them to `data/stands.csv`. **Drivers:** 20–30. Daytime, in pairs, never blocking their work.

**Say first:**
> "We are students working on getting accident victims to the right hospital. Can I ask three quick questions? We will not record your name, number or vehicle. You can stop whenever you like."

Ask separately before filming. No filming of anyone who says no.

**Rules:** ask drivers before they can hear each other's answers where possible; do not hint or correct during the baseline; write what they say.

| Set | Id | Category | Scenario (translate, and read the same way every time) |
|---|---|---|---|
| Baseline | B1 | head | "A rider has fallen near this stand. They hit their head and are not waking properly. You are taking them. Which hospital?" |
| Baseline | B2 | airway_bleeding | "Someone hit by a car near here is bleeding heavily from the thigh and it will not stop. Which hospital?" |
| Baseline | B3 | fracture | "A rider fell near here. They are awake and talking, and their lower leg looks broken. Which hospital?" |
| With card | C1 | head | "A pedestrian near here was knocked down, is confused and cannot say their name. Which hospital?" |
| With card | C2 | airway_bleeding | "A cyclist near here is struggling to breathe after a blow to the chest. Which hospital?" |
| With card | C3 | fracture | "A passenger near here is awake with a broken arm. Which hospital?" |
| Recall | R1 | head | "Someone fell from a scooter near here, hit their head and keeps passing out. Which hospital?" |
| Recall | R2 | airway_bleeding | "A walker hit near here has a deep cut that keeps pouring blood. Which hospital?" |
| Recall | R3 | fracture | "A rider near here is awake, with a broken wrist and ankle. Which hospital?" |

After the baseline, give the card and ask set C. Next day, ask set R **without** showing the card, and note whether they received one (`had_card_before`).

**After the last question**, always tell them the right destinations and hand them a card, so nobody leaves with a wrong idea.

### Paper sheet (copy as needed)

| Stand | Date, time | Phase | Scenario | Hospital named (or "don't know") | Seconds | Had card before? |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |
| | | | | | | |
| | | | | | | |
| | | | | | | |
| | | | | | | |

## 4. Check travel times

Eight or more stand-to-hospital trips: some by day, some at night, one towards the edge of town. Ride normally and legally. Do not look at the phone while riding; note start and arrival times when stopped, or have a pillion do it. Enter them in `data/drive_times.csv`. Do not go out just to ride in unsafe rain.

## 5. Doctor review (if you can find one)

Ask a doctor, ideally in emergency medicine or surgery:
1. Are the three categories and the "not sure" row safe for a lay person?
2. What should `T`, the extra minutes allowed for a head injury, be?
3. Are the card's first-aid lines right?

Set `doctor_reviewed` in `config.json` only after a real review. Name them only with permission.

## 6. Film

- A real stand and one real question and answer (with consent; face optional).
- Card printing, and a driver reading it.
- Screen recording of the commands running.
- Blur faces and number plates you did not get consent for. No copyrighted music. 2 minutes at most.

## Detector footage and the three questions

- **Footage:** film ordinary traffic from a fixed, public spot, far enough that faces and plates are unreadable, by day and by night. Do not stage anything on a road. For crashes use public clips whose terms allow it, and keep them out of the repository. List them in `videos/clips.csv` (see README).
- **Three questions:** describe an injury to 5 people who have not seen the app, hand each the public screen, and time how long the report and three answers take. Note wrong answers. No names.

## 7. Before submitting

- [ ] Card 01 is a PDF or Word file with all eight points and no brackets left.
- [ ] Every number in the card, README and video comes from your own files or a listed source.
- [ ] Sources marked "Summary" in the ideation have been opened, or removed.
- [ ] README has all eight sections and links to the video and deck.
- [ ] The video is 2 minutes or less.
- [ ] Drive links open in a private window.
- [ ] No driver names, numbers or faces in the ZIP.
