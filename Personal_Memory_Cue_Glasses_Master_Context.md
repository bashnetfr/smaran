# Personal Memory Cue Glasses — Master Project Context

**Document type:** Comprehensive project context, technical guide, implementation notes, and hackathon decision record  
**Working title:** Personal Memory Cue Glasses  
**Status:** Concept and prototype planning; not a clinically validated product  
**Context date:** 5 December 2026  
**Primary prototype target:** A webcam-and-laptop demonstration, optionally displayed through a VR headset  
**Intended longer-term product:** Lightweight smart glasses paired with a phone  

---

## How to use this document

This file consolidates the original project brief and the later discussion about the concept, technical design, Python libraries, laptop capability, and an eight-hour hackathon decision.

It distinguishes between:

- **Original project brief:** The idea, structure, goals, references, and proposed features from the initial `Personal Memory Cue Glasses.md` file.
- **Technical explanation:** Plain-language explanations of how the proposed system and its software components work.
- **Recommendations:** Suggested design or engineering decisions. These are not measured results.
- **Unverified assumptions:** Details that must be tested on the actual laptop, model, camera, operating system, and volunteers before being treated as facts.

This document is deliberately comprehensive. It is intended to be useful as context for future design, coding, documentation, presentations, or handoff to another developer.

## Table of contents

1. Executive summary
2. The problem and intended impact
3. Users and stakeholders
4. Product concept and core differentiators
5. Example user journey
6. Scope: prototype, future product, and non-goals
7. System architecture
8. Face detection and recognition explained
9. Recognition safety and decision logic
10. Life Cards and personalisation
11. Audio and visual output
12. Caregiver dashboard and user flows
13. Privacy, ethics, and safety
14. Hardware: current laptop assessment
15. Recommended software stack
16. Python fundamentals needed for the project
17. Library guide and syntax examples
18. Suggested project folder structure
19. Prototype development plan
20. Testing and evaluation plan
21. Risks and mitigations
22. Demonstration and five-minute pitch
23. Judge questions and suggested answers
24. Longer-term product roadmap
25. Eight-hour hackathon feasibility assessment
26. Alternative ideas discussed for the “Real World Impact” theme
27. Current recommendations and open questions
28. Original project references

---

# 1. Executive summary

Personal Memory Cue Glasses is a proposed wearable assistive system for people with early-stage Alzheimer's disease. Its purpose is to help the wearer access information about familiar people during social interactions.

A camera mounted on the glasses captures the scene in front of the wearer. A connected processing device (a laptop in the competition prototype and potentially a smartphone in a future product) detects faces and compares them with a small, closed list of people who have been enrolled with consent. When the system obtains a sufficiently reliable match, it retrieves a caregiver-prepared profile called a **Life Card** and provides a short audio and/or visual reminder.

For example:

> “This is Sarah, your daughter. You enjoy cooking together.”

The system is not intended to restore memory, treat Alzheimer's, diagnose a condition, or replace family members or professional care. It aims to provide contextual reminders that may make familiar social interactions more comfortable.

The strongest differentiator is not face recognition by itself. Similar face-recognition and memory-assistance concepts already exist. The proposed differentiation is the combination of:

- Caregiver-authored Life Cards rather than bare name labels.
- Three adjustable cue levels per person.
- Optional family-recorded voice greetings.
- A conservative “silence when unsure” policy.
- A passive experience that does not require a wake word or command.
- Local processing, a closed set of consented people, and deletion controls.
- Evaluation that reports false matches, missed recognitions, uncertain results, and latency rather than only a headline accuracy number.

The original project brief proposed a one-month build using a VR headset, webcam, and laptop as demonstration hardware. A later assessment concluded that this is a plausible proof-of-concept architecture, but that a full, polished smart-glasses product is far beyond a one-month student prototype.

**Overall position:** The project is meaningful and technically interesting. Build the small, reliable laptop-based workflow first. Treat the VR headset as optional display hardware, not as the core of the project.

# 2. The problem and intended impact

## 2.1 The problem

People living with Alzheimer's may have difficulty recalling names, relationships, or other information about familiar people. In a social situation, a person may recognise that someone is familiar but struggle to remember who they are. This can cause discomfort, embarrassment, anxiety, or withdrawal from social interactions.

A conventional phone reminder requires the user to initiate a sequence of actions: find the phone, unlock it, open an application, search for a person, and read the information. That interaction may itself be difficult for someone who struggles with memory, attention, or initiating tasks.

The proposed glasses aim to reduce the number of actions required from the wearer. They are designed to provide a short reminder automatically when an enrolled person is recognised with sufficient confidence.

## 2.2 Problem statement from the original brief

The original brief framed the problem as:

> There is no affordable, person-centred, privacy-respecting aid that automatically reminds a person with early-stage Alzheimer's who they are looking at, in a way the caregiver can tailor and the wearer can accept.

This should be treated as the project's adopted problem statement, not as proof that no similar product exists. The original competitor review itself identified related projects. A safer external-facing claim is that the project aims to address a specific combination of personalisation, caregiver control, conservative recognition, and privacy.

## 2.3 Intended impact

The intended impact is to:

- Support the wearer during familiar social interactions.
- Provide useful context when a name or relationship is difficult to recall.
- Give caregivers a simple way to prepare and adjust reminders.
- Avoid adding complex tasks for the wearer.
- Respect the privacy and dignity of both the wearer and enrolled people.

The project must not claim that it restores lost memories, prevents Alzheimer's progression, improves cognition, or treats disease. Those would require evidence that this prototype does not have.

# 3. Users and stakeholders

## 3.1 Wearer

The person with early-stage Alzheimer's who uses the glasses.

Needs:
- Dignity and comfort.
- Gentle, brief reminders.
- A simple way to pause or stop the system.
- No requirement to learn commands or operate a complicated interface.
- Control over whether reminders are welcome.

## 3.2 Caregiver

A family member or other trusted caregiver who prepares and manages the information.

Needs:
- Easy enrolment of people.
- Simple Life Card editing.
- Control over cue levels, language, voice, and quiet mode.
- Clear consent and deletion controls.
- A manageable setup process.

The original brief suggested a target of enrolling a person in under approximately five minutes. That is a design target to test, not an existing result.

## 3.3 Enrolled family members and friends

These are the people whose facial data and optional voice clips are enrolled.

Needs:
- Clear information about what is being collected and why.
- Meaningful consent and the ability to withdraw it.
- No requirement to install an app merely to be recognised.
- Respect for privacy in public or shared spaces.

## 3.4 Other stakeholders

- Clinicians and dementia organisations: responsible testing, safety, and evidence.
- Judges and future partners: feasibility, differentiation, impact, and honest limitations.
- Potential platform or hardware providers: compatibility, policy approval, and technical access.

# 4. Product concept and core differentiators

## 4.1 Life Cards instead of name tags

Each enrolled person has a profile containing information chosen by the caregiver and, where possible, the wearer.

A sample Life Card:

| Field | Example |
|---|---|
| Preferred name | Sarah |
| Relationship | Your daughter |
| Memory cue | You enjoy cooking together |
| Optional last-visit note | She visited recently |
| Optional family voice | Short greeting recorded by Sarah |
| Cue level | Level 3 |
| Language | English |
| Voice enabled | Yes |
| Consent record | Person, date, and consent status |

The system should retrieve this information. It should not invent memories or use a generative chatbot to fabricate personal history.

## 4.2 Three cue levels

The caregiver can choose the amount of information shown or spoken for each enrolled person.

- **Level 1 — Name only:** “This is Sarah.”
- **Level 2 — Name and relationship:** “This is Sarah, your daughter.”
- **Level 3 — Name, relationship, and memory cue:** “This is Sarah, your daughter. You enjoy cooking together.”

The levels can be different for different people and may be adjusted as the wearer's needs or preferences change.

## 4.3 Silence when unsure

The system should not announce the closest name merely because someone is the closest match. It should only provide a cue when the identity satisfies a calibrated acceptance rule and remains consistent across several usable frames.

A wrong name may be more harmful than no name. Therefore, uncertain and unknown results should produce no identity announcement.

## 4.4 Passive operation

The intended wearer does not need to say a wake word or press a button for ordinary recognition. The system observes the forward camera view and considers whether a useful reminder should be delivered.

This does not mean the wearer loses control. The wearer should have an accessible pause/off control, and caregivers should be able to configure quiet mode.

## 4.5 Optional family voice greeting

A family member may record a short greeting, such as “Hi Mum, it’s Sarah.” The system can play it after a confident recognition, once per encounter or cooldown period.

This feature must be optional per person. A recording may be upsetting or inappropriate in some circumstances, so it should be easy to disable.

## 4.6 Other proposed features

- Optional caregiver-written context since last visit.
- A local visit log, if there is a justified need and the wearer accepts it.
- Per-person cue and voice controls.
- Text size, contrast, language, speech-rate, and volume settings.
- A discreet future glasses design.

**Scope recommendation:** Do not include visit tracking or isolation analytics in the first MVP. They add privacy implications and are not necessary to prove the main concept.

# 5. Example user journey

Imagine Mary uses the glasses. Her daughter Sarah has been enrolled.

1. A caregiver obtains appropriate consent and registers Sarah.
2. The caregiver prepares Sarah's Life Card: preferred name, relationship, memory cue, and cue level.
3. Mary wears the glasses. A forward-facing camera captures the scene.
4. Sarah enters the camera view.
5. The software detects Sarah's face, checks image quality, creates a facial embedding, and compares it with enrolled embeddings.
6. The system requires a sufficiently reliable and consistent result.
7. It retrieves Sarah's Life Card.
8. It speaks and/or displays the reminder selected by the caregiver.
9. The system starts a cooldown so it does not repeat the reminder constantly.
10. If a stranger enters, the system remains silent and does not enrol or save the stranger's face.
11. If Sarah is poorly lit, blurred, partially covered, or the match is unstable, the system remains silent.

The experience is designed to be automatic for the wearer, while the caregiver manages setup and preferences.

# 6. Scope: prototype, future product, and non-goals

## 6.1 Competition prototype scope

The original brief proposed:

- Face enrolment.
- Face detection and recognition.
- Recognised / uncertain / unknown decision states.
- Life Cards.
- Three cue levels.
- Text-to-speech and optional family voice clip.
- On-screen overlay.
- Simple local caregiver dashboard.
- Local data protection, consent, and deletion.
- Technical and usability evaluation.

## 6.2 Recommended MVP scope

For a short build, prioritise:

1. Webcam capture.
2. Enrolment of a small number of consenting volunteers.
3. Face detection and embedding generation.
4. Matching against enrolled people.
5. A conservative unknown/uncertain outcome.
6. One simple Life Card per person.
7. Name and relationship reminder.
8. Basic offline speech or visual output.
9. A simple enrolment/deletion interface.
10. A small test set and honest performance report.

Add Level 3 memory cues, family recordings, VR display, advanced styling, and multilingual settings only after the basic workflow is stable.

## 6.3 Future product scope

Potential later development:
- Lightweight smart glasses with camera and open-ear audio.
- Smartphone as the processing device.
- Optional display if supported by the glasses hardware.
- Better multilingual support.
- Co-design with people living with dementia.
- Larger, more diverse technical testing.
- Ethically approved research with people with dementia.

## 6.4 Deliberate non-goals

The initial project does not attempt to provide:
- Alzheimer's diagnosis or treatment.
- Memory restoration or disease-progression prediction.
- Medication tracking.
- GPS or continuous location tracking.
- Object recognition.
- A general-purpose AI chatbot.
- Stranger identification or public face search.
- Cloud accounts or remote biometric lookup.
- Safety-critical navigation or emergency decisions.

# 7. System architecture

## 7.1 Demo architecture

The prototype uses a webcam, laptop, and optionally a VR headset.

```text
USB webcam mounted at approximate eye level
        |
        v
Laptop running Python
        |
        +--> OpenCV captures frames
        |
        +--> Face detection
        |
        +--> Face alignment / image-quality checks
        |
        +--> Face embedding generation
        |
        +--> Compare with enrolled local embeddings
        |
        +--> Decision engine
        |       - recognised
        |       - uncertain
        |       - unknown
        |
        +--> Retrieve Life Card from SQLite
        |
        +--> Build reminder from selected cue level
        |
        +--> Audio output (TTS or optional family recording)
        |
        +--> Visual overlay (laptop screen or VR display)
        |
        +--> Local caregiver dashboard (Flask)
```

If the headset fails, the laptop screen is the fallback. The laptop should remain the primary proof-of-concept platform.

## 7.2 Future product architecture

```text
Smart glasses
  - Camera
  - Open-ear audio / hearing-aid output
  - Optional display
        |
        | supported wireless connection
        v
Smartphone
  - Face detection and recognition
  - Local embeddings and Life Card data
  - Decision logic
  - Audio and app settings
  - Caregiver interface
```

The phone would replace the laptop as the processing device. This is a future architecture, not something delivered by the current prototype.

## 7.3 Important camera/gaze distinction

A forward-facing webcam sees the scene ahead of the wearer. It does **not** automatically know exactly where the wearer's eyes are looking.

For the first prototype, describe the system as recognising a suitable face in the forward camera view. It may select the most central, clear, stable face using position, size, image quality, and dwell time.

Actual gaze tracking would require additional eye-tracking hardware or a separate gaze-estimation approach. It should not be promised in the MVP.

# 8. Face detection and recognition explained

These are two different operations.

## 8.1 Face detection: “Where is a face?”

The detector searches an image and returns locations of faces, often as bounding boxes.

For example, it might find three faces and report their coordinates. At this stage it has not determined whether they belong to Sarah, John, or anyone else.

## 8.2 Image quality checks

Before recognition, the software should reject or defer faces that are:
- Too small.
- Too blurry.
- Too dark or overexposed.
- Too heavily occluded.
- At an angle or distance where the model is unreliable.

Poor conditions should tend toward “uncertain,” not a guess.

## 8.3 Face embeddings: “What numerical representation does this model produce?”

A trained recognition model converts a face image into a vector (a list of numbers) called an embedding.

The system stores embeddings for enrolled people. During operation it generates an embedding for a live face and compares it with the stored representations.

Embeddings are not anonymous data. They can still be biometric identifiers and must be protected accordingly.

## 8.4 Similarity or distance

A recognition system compares two embeddings using a metric such as cosine similarity or Euclidean distance, depending on the model and its expected workflow.

The model's score is not automatically a calibrated probability that the person is correct. A threshold must be calibrated on representative positive and negative test examples.

The closest match is not necessarily an acceptable match. The system needs an unknown-person rejection rule.

# 9. Recognition safety and decision logic

## 9.1 Three outcomes

| Outcome | Meaning | Action |
|---|---|---|
| Recognised | A match passes quality, threshold, and consistency rules | Retrieve Life Card and deliver cue |
| Uncertain | A possible match exists, but evidence is insufficient or inconsistent | No announcement |
| Unknown | No enrolled identity is close enough | No announcement; do not store the face |

## 9.2 Recommended safety mechanisms

1. **Threshold calibration:** Use the model's documented metric and calibrate an acceptance threshold with test data. Do not copy a generic threshold such as 0.6 without verifying that it applies to the selected model and metric.
2. **Multi-frame confirmation:** Require the same identity to remain consistent across several usable frames.
3. **Dwell time:** Require the selected face to remain in the chosen camera region for a short period before announcing.
4. **Cooldown:** Avoid repeating the same person's reminder continuously.
5. **One person at a time:** For the MVP, process only one selected face at a time to avoid overlapping announcements.
6. **Quiet mode:** Let the caregiver pause reminders, and provide an accessible wearer-controlled pause/off option.
7. **Volume limit:** Avoid unexpectedly loud audio.
8. **Degraded conditions:** Poor lighting, blur, distance, or occlusion should cause an uncertain result rather than a guessed identity.
9. **No unsafe fallback:** If the model, database, or camera fails, do not announce a name.

## 9.3 Dwell time and cooldown

Dwell time helps prevent a passing person from triggering a reminder immediately.

Cooldown prevents repeated announcements. For example, after announcing Sarah, the program can wait for a configured period before announcing Sarah again.

Both values should be configurable and tested for comfort. They should not be treated as proof of identity.

# 10. Life Cards and personalisation

## 10.1 Suggested Life Card fields

- Unique person ID.
- Preferred name.
- Optional full name.
- Relationship in the wearer's preferred wording.
- Optional short, positive, factual memory cue.
- Optional last-visit note (consider excluding from MVP).
- Optional audio clip path.
- Cue level (1, 2, or 3).
- Voice enabled/disabled.
- Language.
- Cooldown override, if needed.
- Consent status, who recorded it, and date.

## 10.2 Example

```python
person = {
    "id": 1,
    "preferred_name": "Sarah",
    "relationship": "Your daughter",
    "memory_cue": "You enjoy cooking together",
    "cue_level": 3,
    "voice_enabled": True,
    "language": "English"
}
```

This is an illustrative Python dictionary, not a final database schema.

## 10.3 Memory cue rules

- Keep cues short, positive, and factual.
- The caregiver should write or approve cues.
- Do not invent events or relationships.
- Avoid sensitive or potentially distressing information.
- Allow the wearer to indicate that a cue or voice greeting is unwelcome.
- Consider whether a detailed cue should be spoken aloud in public.
- Make Level 1 or quiet mode easy to select.

## 10.4 Wearer control

The caregiver manages setup, but the wearer's dignity and preferences come first. The wearer should have a simple way to pause or switch off the device. The interface should not assume that a caregiver can override all of the wearer's preferences.

# 11. Audio and visual output

## 11.1 Visual output

The prototype may display:
- A camera feed.
- A simple face box.
- A short cue near the lower part of the image.
- Large, high-contrast text.
- A cue that fades after a few seconds.

Only show identity information after a sufficiently reliable match.

## 11.2 Audio options

| Option | Advantages | Limitations |
|---|---|---|
| In-ear earbuds | Clear sound | Can block ambient sound, be uncomfortable, or conflict with hearing aids |
| Bone conduction | Leaves ear canal open | Sound may be quieter or less clear; some people dislike the vibration |
| Open-ear air-conduction speaker | Ears remain open; often clearer than bone conduction | Nearby people may overhear |

The original brief favoured open-ear audio for a future product. For the laptop prototype, a low-volume speaker or one earbud is sufficient. Audio comfort must be tested rather than assumed.

## 11.3 Audio concurrency

A simple speech call may block the Python program while it speaks. In the finished application, speech should be managed separately (for example, through a worker or controlled queue) so camera capture and display do not freeze.

# 12. Caregiver dashboard and user flows

## 12.1 Enrolment flow

1. Explain the system and obtain appropriate consent.
2. Capture approximately 5–10 enrolment images in varied lighting and angles, if that approach is suitable for the model.
3. Check image quality.
4. Generate embeddings.
5. Discard enrolment photographs after processing if that is the chosen data policy.
6. Create the Life Card.
7. Choose cue level, language, voice, and cooldown.
8. Run an enrolment self-test.
9. Add the person to the local list with edit, pause, and delete controls.

The number of images is a proposal and should be tested. Avoid using the same images for both enrolment and final performance evaluation.

## 12.2 Runtime flow

Camera frame → face detection → quality check → embedding → match → temporal confirmation → decision → Life Card lookup → audio/visual cue → cooldown.

## 12.3 Visitor flow

An unregistered visitor is not identified. The system stays silent and does not store their face.

## 12.4 Deletion flow

A deletion action should remove the person's embeddings, Life Card, voice clip, and related local log entries. The deletion process should also handle backups or exported copies if any exist.

## 12.5 Suggested dashboard pages

1. **Overview:** system status and number of enrolled people.
2. **People:** list, add, pause, edit, and delete enrolled people.
3. **Life Card editor:** preferred name, relationship, memory cue, language, and voice settings.
4. **Reminder settings:** cue levels, text size, speech rate, volume, cooldown, and quiet mode.
5. **Privacy and consent:** consent records, deletion, and data-retention settings.

For a one-day prototype, a simple form and list are enough. A polished dashboard is not the first priority.

# 13. Privacy, ethics, and safety

Facial recognition through wearable cameras is sensitive because people may be identifiable at a distance and without clear awareness. Privacy must be a core system requirement.

## 13.1 Proposed privacy commitments

- Local processing wherever technically possible.
- Closed-set recognition: only explicitly enrolled people are candidates.
- No stranger search or public identity lookup.
- Do not store or log unknown faces.
- Do not record continuous video.
- Store embeddings rather than original images after enrolment if this is the selected policy.
- Encrypt sensitive data at rest.
- Protect encryption keys; do not hardcode keys in source code.
- Record consent and support withdrawal.
- Provide one-tap deletion.
- Keep logs off by default unless there is a clear, accepted need.
- Use a camera activity indicator and explain the device's operation to people nearby.
- Provide an accessible pause/off control for the wearer.

**Important:** Embeddings remain sensitive biometric data. Storing embeddings instead of photographs does not make the data anonymous.

## 13.2 Consent and capacity

A caregiver's permission is not automatically a substitute for the wearer's own preferences or legally valid consent. The design and any future research must consider the person's ability to consent, ongoing assent, the right to refuse, and the right to stop using the device. Applicable local legal and ethical requirements must be checked.

## 13.3 Testing ethics

For a student prototype, use informed, voluntary adult volunteers for technical testing. Do not test on people with dementia without appropriate formal ethical approval and oversight. Caregiver interviews can be conducted separately with informed consent.

## 13.4 Honest limitations statement

Suggested presentation wording:

> This is an assistive technology prototype, not a medical device or treatment. It has not been clinically validated on people with Alzheimer's. Technical results come from a small volunteer test set. It is designed to remain silent when recognition is uncertain, but it cannot guarantee perfect identification.

# 14. Hardware: current laptop assessment

The intended prototype laptop is a Dell Latitude E7470 with the following user-provided specifications.

## 14.1 CPU output

From `lscpu`:

- Intel Core i5-6300U, 2.40 GHz base frequency.
- 2 physical cores.
- 4 logical processors (2 threads per core through Hyper-Threading).
- Maximum reported turbo frequency: 3.00 GHz.
- x86_64 architecture.
- AVX2, FMA, SSE4.1, SSE4.2, and AES instruction flags are present.
- 3 MB L3 cache.

Four logical processors do not mean four full physical cores. Hyper-Threading helps the CPU handle multiple threads but does not double the performance of two physical cores.

AVX2 and FMA can help compatible numerical and machine-learning libraries accelerate operations on the CPU. They do not guarantee that every model will run quickly.

## 14.2 RAM and swap output

From `free -h` at the time of the command:

```text
Mem:  total 7.6Gi  used 3.0Gi  free 2.6Gi  shared 400Mi  buff/cache 2.8Gi  available 4.6Gi
Swap: total 7.6Gi  used 365Mi  free 7.3Gi
```

Interpretation:
- Linux reports approximately 7.6 GiB usable RAM from the nominal 8 GB machine.
- 4.6 GiB was reported as available at that moment.
- `free` is not the same as `available`; Linux uses otherwise-unused RAM for caches that can be reclaimed.
- Swap is SSD-backed virtual memory and is much slower than RAM. It can help avoid out-of-memory failures, but frequent swapping can make the program feel slow.
- The snapshot does not prove how much RAM the completed application will use. Measure while running the actual model.

## 14.3 GPU output

From `lspci`:

- Intel Skylake-U GT2 / Intel HD Graphics 520 integrated graphics.
- Kernel driver in use: `i915`.

This is an integrated GPU, not a dedicated NVIDIA CUDA GPU. The first prototype should use ONNX Runtime's CPU execution provider. The integrated GPU can handle normal display work, but demanding 3D VR rendering is not recommended.

## 14.4 Storage

The laptop has previously been described as having a 256 GB SSD. This is enough for the initial code, virtual environment, model files, and a small local database, but keep backups and model downloads organised.

## 14.5 Overall feasibility

The laptop is suitable for developing and attempting a small proof-of-concept. It is not a high-performance AI workstation.

Likely manageable tasks:
- Webcam capture with OpenCV.
- Basic face detection.
- Embedding generation for a small number of faces, subject to model speed.
- Comparing a current embedding with a small local set of enrolled embeddings.
- SQLite operations.
- Life Card retrieval.
- Basic local Flask dashboard.
- Offline text-to-speech.
- Simple 2D camera overlay.

Potential bottlenecks:
- Repeated face detection and embedding generation.
- High resolution or many faces in a frame.
- Running a heavy model together with multiple browser tabs, VS Code, and other applications.
- Simultaneous high-FPS capture, recognition, audio, and VR rendering.

## 14.6 Suggested starting optimisation settings

These are starting experiments, not guaranteed performance figures:

- Webcam resolution: begin at 640 × 480.
- Face detector input: try 320 × 320, then adjust if small faces are missed.
- Recognition frequency: try approximately 3–5 recognition checks per second.
- Process one selected face at a time for the MVP.
- Run inference on CPU.
- Keep camera capture/display separate from recognition work.
- Avoid loading multiple recognition models at once.
- Benchmark actual latency, RAM, and CPU use.
- Use the laptop screen as the primary display; treat VR as optional.

Reducing recognition frequency can lower CPU load. It does not mean the camera itself must capture only 3–5 frames per second; the video feed and recognition schedule can be decoupled.

## 14.7 Model-selection discussion

The earlier discussion considered InsightFace model packages such as `buffalo_l`, `buffalo_m`, and `buffalo_s`.

- `buffalo_l` is larger and computationally heavier.
- `buffalo_m` was suggested as a first benchmark because its detector is smaller than the `buffalo_l` detector while the package's model documentation reports comparable recognition results to `buffalo_l`.
- `buffalo_s` is smaller and uses a lightweight recognition architecture, but smaller models can involve accuracy trade-offs.

A model-package file size is not the same as RAM use or runtime speed. Do not select a model from package size or a published benchmark alone. Test at least the candidate model(s) on the actual laptop and with the intended camera conditions.

**Licensing caution:** InsightFace's Python package licence and pretrained model-weight licences are not necessarily the same. The distributed pretrained model weights have been described by InsightFace as restricted to non-commercial research use. Check the current model licence before any commercial use or distribution.

## 14.8 Suggested monitoring commands

```bash
btop
```

Live CPU, RAM, and process monitoring. Install on Arch with:

```bash
sudo pacman -S btop
```

Swap activity:

```bash
vmstat 1
```

Pay attention to `si` (swap-in) and `so` (swap-out). Sustained heavy swap activity under load can indicate memory pressure.

Check ONNX Runtime providers:

```bash
python -c "import onnxruntime as ort; print(ort.get_available_providers())"
```

The important provider for the initial laptop setup is `CPUExecutionProvider`.

# 15. Recommended software stack

| Component | Suggested technology | Responsibility |
|---|---|---|
| Main language | Python 3 | Coordinates the application |
| Camera and image processing | OpenCV | Captures frames, draws boxes, resizes and displays images |
| Numerical arrays | NumPy | Handles image arrays and embeddings |
| Face analysis | InsightFace (candidate) | Face detection, landmarks, and embeddings |
| Model execution | ONNX Runtime | Executes compatible neural-network models |
| Local data | SQLite (`sqlite3`) | Stores people, Life Cards, settings, and possibly embeddings |
| Speech | `pyttsx3` or Piper | Converts reminder text to speech |
| Local web interface | Flask | Caregiver dashboard |
| Web styling | HTML and CSS | Dashboard structure and appearance |

These are candidates for the prototype, not a requirement to use every option. Pick one implementation for each role and keep the project simple.

# 16. Python fundamentals needed for the project

A developer should understand these ideas before trying to integrate every library.

## 16.1 Variables and assignment

```python
name = "Sarah"
cue_level = 3
```

`=` assigns a value to a variable.

## 16.2 Imports

```python
import cv2
import numpy as np
from insightface.app import FaceAnalysis
```

`import` makes a module available. The installed package name and the import name can differ. For example, the OpenCV package is installed as `opencv-python` but imported as `cv2`.

## 16.3 Functions

```python
def build_message(name, relationship):
    return f"This is {name}, {relationship}."
```

`def` defines a function. Parameters receive input values. `return` sends a result back to the caller.

## 16.4 Conditions

```python
if recognised:
    print("Deliver cue")
else:
    print("Stay silent")
```

The indentation defines which statements belong to the condition.

## 16.5 Loops

```python
for face in faces:
    print(face.bbox)
```

A `for` loop repeats code for each item in a collection.

```python
while True:
    # capture and process frames
    pass
```

A `while` loop repeats while its condition is true. The application needs a safe way to break out of it.

## 16.6 Objects and methods

```python
camera = cv2.VideoCapture(0)
success, frame = camera.read()
```

`camera` is an object. `read()` is a method associated with that object.

## 16.7 Classes

```python
class Person:
    def __init__(self, name, relationship):
        self.name = name
        self.relationship = relationship

sarah = Person("Sarah", "Your daughter")
```

A class is a blueprint for creating objects. `__init__` initialises a new object. `self` refers to that particular object.

## 16.8 Dictionaries

```python
person = {
    "name": "Sarah",
    "relationship": "Your daughter",
    "cue_level": 3
}

print(person["name"])
```

A dictionary stores key-value pairs. It is useful for representing a Life Card in Python.

## 16.9 f-strings

```python
message = f"This is {person['name']}, {person['relationship']}."
```

An f-string inserts variable values into text.

## 16.10 Modules

A Python file can be imported by another Python file.

For example, `speech.py`:

```python
def speak(message):
    print(message)
```

Then `main.py`:

```python
from speech import speak
speak("This is Sarah.")
```

This is how the project will be divided into smaller files.

## 16.11 Exceptions and cleanup

```python
try:
    # code that might fail
    pass
except RuntimeError as error:
    print("Error:", error)
finally:
    # cleanup operations
    pass
```

Use error handling for camera, database, and model failures. Ensure the camera is released and other resources are cleaned up.

# 17. Library guide and syntax examples

This section explains each library's role and the main syntax used by the project.

## 17.1 OpenCV (`cv2`)

**Purpose:** Camera capture, video frames, image manipulation, drawing, and display.

Install:

```bash
python -m pip install opencv-python
```

Import and version check:

```python
import cv2
print(cv2.__version__)
```

Open the default camera:

```python
camera = cv2.VideoCapture(0)
if not camera.isOpened():
    raise RuntimeError("Could not open camera")
```

Capture a frame:

```python
success, frame = camera.read()
if success:
    print(frame.shape)
```

Display it:

```python
cv2.imshow("Memory Cue Glasses", frame)
cv2.waitKey(1)
```

Release resources:

```python
camera.release()
cv2.destroyAllWindows()
```

Draw a rectangle:

```python
cv2.rectangle(
    frame,
    (x1, y1),
    (x2, y2),
    (0, 255, 0),
    2
)
```

Draw text:

```python
cv2.putText(
    frame,
    "Sarah",
    (x1, y1 - 10),
    cv2.FONT_HERSHEY_SIMPLEX,
    0.8,
    (0, 255, 0),
    2
)
```

Useful functions:
- `cv2.VideoCapture(index)` — open a camera or video source.
- `camera.read()` — read a frame.
- `camera.isOpened()` — check whether the source opened.
- `camera.release()` — release the source.
- `cv2.imshow()` — display an image.
- `cv2.waitKey()` — process window events and keyboard input.
- `cv2.destroyAllWindows()` — close OpenCV windows.
- `cv2.resize()` — resize an image.
- `cv2.cvtColor()` — convert colour formats.
- `cv2.rectangle()` — draw a rectangle.
- `cv2.putText()` — draw text.

OpenCV commonly stores colour images in BGR channel order, not RGB. Convert or reorder channels if a model expects another format.

Example webcam program:

```python
import cv2

camera = cv2.VideoCapture(0)
if not camera.isOpened():
    raise RuntimeError("Could not open camera")

try:
    while True:
        success, frame = camera.read()
        if not success:
            print("Failed to capture frame")
            break

        cv2.imshow("Memory Cue Glasses", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
finally:
    camera.release()
    cv2.destroyAllWindows()
```

## 17.2 NumPy (`numpy`, conventionally imported as `np`)

**Purpose:** Numerical arrays, image data, and mathematical comparison of embeddings.

Install:

```bash
python -m pip install numpy
```

Create an array:

```python
import numpy as np
numbers = np.array([10, 20, 30, 40])
print(numbers * 2)
```

OpenCV frames are NumPy arrays. A typical 640 × 480 three-channel frame has a shape similar to:

```text
(480, 640, 3)
```

Inspect an image:

```python
print(frame.shape)
print(frame.dtype)
```

Create and compare illustrative vectors:

```python
registered = np.array([0.2, 0.4, 0.8])
current = np.array([0.3, 0.4, 0.7])

similarity = np.dot(registered, current) / (
    np.linalg.norm(registered) * np.linalg.norm(current)
)
print(similarity)
```

This demonstrates cosine similarity. The values and vectors are illustrative. The selected recognition model's expected metric, normalisation, and threshold must be respected. Do not assume every face model should be compared using this exact code.

Useful NumPy functions:
- `np.array()` — create an array.
- `.shape` — inspect dimensions.
- `.dtype` — inspect data type.
- `np.dot()` — dot product.
- `np.linalg.norm()` — vector magnitude.
- `np.mean()` — average.
- `np.linalg` — linear algebra functions.

## 17.3 InsightFace

**Purpose:** Face detection, face landmarks/alignment, and face embeddings using pretrained models.

Install:

```bash
python -m pip install insightface
```

Import:

```python
from insightface.app import FaceAnalysis
```

Create an analysis object and configure it to use CPU execution:

```python
app = FaceAnalysis(
    name="buffalo_m",
    providers=["CPUExecutionProvider"]
)
app.prepare(
    ctx_id=-1,
    det_size=(320, 320)
)
```

**Version/configuration note:** InsightFace's `ctx_id` behaviour and provider configuration should be checked against the exact installed version and its official examples. CPU-only execution is the intention. The code above is a starting configuration to test, not a guarantee for every version or package layout.

Process an image:

```python
faces = app.get(frame)
```

Iterate through results:

```python
for face in faces:
    print(face.bbox)
    print(face.det_score)
    print(face.embedding)
```

Typical meanings:
- `face.bbox` — face bounding-box coordinates.
- `face.det_score` — face detector score; this is not identity confidence.
- `face.embedding` — numerical face representation.

Draw detected faces:

```python
for face in faces:
    x1, y1, x2, y2 = face.bbox.astype(int)
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
```

InsightFace performs the model operations; the application still needs to implement enrolment, database storage, matching, threshold calibration, temporal confirmation, unknown rejection, and Life Card retrieval.

Model-selection notes:
- `buffalo_l`: larger model package and heavier detector.
- `buffalo_m`: candidate compromise to benchmark first.
- `buffalo_s`: smaller package and lighter recognition architecture, but test the accuracy trade-off.

Do not infer runtime RAM from downloadable package size. Benchmark each model on the actual laptop.

Licensing: confirm the exact licence of the specific pretrained weights. The model weights may have restrictions even if parts of the Python library are open source.

## 17.4 ONNX Runtime (`onnxruntime`, conventionally imported as `ort`)

**Purpose:** Runs ONNX-format machine-learning models.

Install if needed:

```bash
python -m pip install onnxruntime
```

InsightFace's installation may already install a compatible CPU runtime dependency.

Import and inspect providers:

```python
import onnxruntime as ort
print(ort.get_available_providers())
```

The initial laptop target is `CPUExecutionProvider`.

Direct model loading example:

```python
session = ort.InferenceSession(
    "model.onnx",
    providers=["CPUExecutionProvider"]
)
```

Inspect inputs and outputs:

```python
for item in session.get_inputs():
    print(item.name, item.shape)

for item in session.get_outputs():
    print(item.name, item.shape)
```

Run a model:

```python
outputs = session.run(None, input_dictionary)
```

Direct ONNX usage requires preparing the exact expected tensor shape, data type, colour order, and normalisation. For the first prototype, use InsightFace's higher-level API rather than writing direct model input code.

## 17.5 SQLite (`sqlite3`)

**Purpose:** Local storage for people, Life Cards, settings, consent records, and possibly embeddings.

Python includes the `sqlite3` module:

```python
import sqlite3
connection = sqlite3.connect("memory_cues.db")
cursor = connection.cursor()
```

Create a table:

```python
cursor.execute("""
    CREATE TABLE IF NOT EXISTS people (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        relationship TEXT,
        memory_cue TEXT,
        cue_level INTEGER
    )
""")
connection.commit()
```

Insert a Life Card using parameterised values:

```python
cursor.execute(
    """INSERT INTO people
       (name, relationship, memory_cue, cue_level)
       VALUES (?, ?, ?, ?)""",
    ("Sarah", "Your daughter", "You enjoy cooking together", 3)
)
connection.commit()
```

Retrieve a person:

```python
cursor.execute(
    "SELECT * FROM people WHERE id = ?",
    (1,)
)
person = cursor.fetchone()
```

Common SQL commands:
- `CREATE TABLE` — create a table.
- `INSERT INTO` — add a record.
- `SELECT` — retrieve records.
- `WHERE` — filter records.
- `UPDATE` — change a record.
- `DELETE` — remove records.

Use parameterised queries (`?`) rather than building SQL commands by concatenating user input. Enable and verify foreign-key enforcement when using related tables.

Suggested future schema:

```sql
CREATE TABLE people (
    id INTEGER PRIMARY KEY,
    preferred_name TEXT NOT NULL,
    relationship TEXT,
    memory_cue TEXT,
    cue_level INTEGER DEFAULT 1,
    voice_enabled INTEGER DEFAULT 0,
    voice_path TEXT
);

CREATE TABLE face_embeddings (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL,
    embedding BLOB NOT NULL,
    model_name TEXT NOT NULL,
    FOREIGN KEY (person_id) REFERENCES people(id)
);
```

The embedding format, model version, and data shape must be recorded so embeddings are not accidentally compared across incompatible models.

## 17.6 Text-to-speech with `pyttsx3`

**Purpose:** Converts reminder text into spoken audio, usually without an online service.

Install:

```bash
python -m pip install pyttsx3
```

On Arch Linux, a compatible eSpeak engine may be required. One package to investigate is:

```bash
sudo pacman -S espeak-ng
```

Initialise and speak:

```python
import pyttsx3

engine = pyttsx3.init()
engine.say("This is Sarah, your daughter.")
engine.runAndWait()
```

Change rate and volume:

```python
engine.setProperty("rate", 150)
engine.setProperty("volume", 0.8)
```

Inspect voices:

```python
voices = engine.getProperty("voices")
for voice in voices:
    print(voice.id)
```

`runAndWait()` waits for the speech queue to finish and can block the calling thread. The final application should avoid freezing camera capture while speaking.

Piper is another offline speech option with downloadable voice models. Choose one speech engine for the MVP rather than integrating both.

## 17.7 Flask

**Purpose:** A local web dashboard for caregiver setup and management.

Install:

```bash
python -m pip install flask
```

Basic application:

```python
from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "Personal Memory Cue Glasses"

if __name__ == "__main__":
    app.run(debug=True)
```

Explanation:
- `Flask` is the class imported from the package.
- `app = Flask(__name__)` creates the application.
- `@app.route("/")` is a decorator that maps the homepage URL to the function below it.
- `def home():` defines the route function.
- `return` sends a response to the browser.

Run it:

```bash
python app.py
```

Open the local address shown by Flask, usually `http://127.0.0.1:5000`.

Multiple routes:

```python
@app.route("/")
def home():
    return "Dashboard"

@app.route("/people")
def people():
    return "Registered People"

@app.route("/settings")
def settings():
    return "Settings"
```

HTML templates can be stored in a `templates/` directory and returned with `render_template()`.

Use Flask's development server only for local development. Do not expose a debug server or biometric-data dashboard publicly. Add appropriate authentication and deployment security before any real use beyond a controlled local demo.

# 18. Suggested project folder structure

```text
personal-memory-glasses/
│
├── .venv/
├── main.py
├── camera.py
├── recognition.py
├── matching.py
├── database.py
├── speech.py
├── dashboard.py
├── requirements.txt
│
├── data/
│   └── memory_cues.db
│
├── models/
│
├── templates/
│   ├── index.html
│   ├── people.html
│   └── settings.html
│
└── static/
    └── style.css
```

Responsibilities:
- `main.py`: coordinates and starts the application.
- `camera.py`: webcam operations.
- `recognition.py`: model loading and face embedding extraction.
- `matching.py`: matching, thresholding, temporal confirmation, and cooldown.
- `database.py`: SQLite queries and Life Card operations.
- `speech.py`: speech output and audio queue.
- `dashboard.py`: Flask application and routes.
- `templates/`: HTML pages.
- `static/`: CSS and other static assets.
- `data/`: local database and runtime data.
- `models/`: model files or model configuration, subject to licence.

A `requirements.txt` file records Python dependencies. Generate one from the environment with:

```bash
python -m pip freeze > requirements.txt
```

Install from it with:

```bash
python -m pip install -r requirements.txt
```

# 19. Prototype development plan

## 19.1 One-month original schedule

| Period | Main work | Deliverable |
|---|---|---|
| Week 1 | Camera capture, face pipeline, enrolment, threshold experiments, initial caregiver interviews, consent form | Laptop recognises enrolled people and rejects unknowns in an initial test |
| Week 2 | Life Cards, cue levels, multi-frame confirmation, dwell time, cooldown, speech and overlay | End-to-end reminder workflow |
| Week 3 | Caregiver dashboard, privacy features, technical tests and usability tests | Working application and initial results |
| Week 4 | Feature freeze by day 21, polish, presentation, limitations, roadmap, fallback demo, rehearsal | Competition-ready prototype |

Rules from the original brief:
- Freeze features by day 21.
- Record a backup demonstration video.
- Test headset mounting, latency, and comfort early.
- Keep a laptop-screen fallback.
- Rehearse the presentation at least three times.

## 19.2 Reduced short-build order

For a short hackathon or rapid prototype, use this order:

1. Confirm the Python environment.
2. Open the webcam.
3. Detect faces.
4. Generate embeddings.
5. Enrol one or two consenting volunteers.
6. Match live faces to enrolled identities.
7. Reject unknown/uncertain results.
8. Retrieve one Life Card.
9. Display a name and relationship.
10. Add audio only after the visual workflow works.
11. Test with an unknown volunteer.
12. Prepare a fallback video and explain limitations.

Do not begin with VR integration, a sophisticated dashboard, or advanced features.

# 20. Testing and evaluation plan

## 20.1 Technical test design

The original brief proposed:
- Approximately five enrolled volunteers.
- Five to ten enrolment photos per enrolled person.
- At least 20 unknown people.
- Bright, dim, and mixed lighting.
- Frontal, 30-degree, and 45-degree angles.
- Distances around 1, 2, and 3 metres.
- With and without glasses, caps, or masks.
- Stationary and moving subjects.

These are proposed test conditions, not completed experiments.

## 20.2 Avoid data leakage

Do not use the same photographs for enrolment and final evaluation. Enrolment and test images or video sessions should be separate. Otherwise, the measured performance may be misleading.

## 20.3 Metrics

| Metric | Meaning |
|---|---|
| Correct recognition / true positive rate | How often enrolled people are correctly accepted |
| False acceptance rate | How often an unknown or wrong identity is accepted |
| False rejection rate | How often an enrolled person is rejected |
| Uncertain rate | How often the system declines to identify a face |
| Missed recognition | How often an enrolled person is not detected or matched |
| End-to-end latency | Time from camera capture to delivered cue |
| FPS / processing rate | How many frames or recognition checks are processed per second |

False acceptance is especially important for this use case. A system that sometimes refuses to identify a familiar person may be preferable to one that confidently announces a wrong name.

A zero-false-match result in a small controlled test is not proof of universal safety. Report the number of trials and test conditions.

## 20.4 Results table template

| Condition | Correct | False match | Uncertain / rejected | Notes |
|---|---:|---:|---:|---|
| Bright lighting | — | — | — | — |
| Dim lighting | — | — | — | — |
| Frontal face | — | — | — | — |
| 30-degree angle | — | — | — | — |
| 45-degree angle | — | — | — | — |
| Wearing glasses | — | — | — | — |
| Moving subject | — | — | — | — |
| Unknown people | — | — | — | — |

Fill this table with actual measurements. Do not invent accuracy figures.

## 20.5 Latency benchmark

Measure the time spent in the recognition call separately from the whole user experience. The total user-visible delay includes camera capture, detection, embedding, comparison, temporal confirmation, database lookup, and audio/display response.

An example benchmark skeleton:

```python
import cv2
import time
import statistics
from insightface.app import FaceAnalysis

app = FaceAnalysis(
    name="buffalo_m",
    providers=["CPUExecutionProvider"]
)
app.prepare(ctx_id=-1, det_size=(320, 320))

camera = cv2.VideoCapture(0)
if not camera.isOpened():
    raise RuntimeError("Could not open webcam")

times_ms = []

try:
    for index in range(35):
        success, frame = camera.read()
        if not success:
            continue

        start = time.perf_counter()
        faces = app.get(frame)
        elapsed_ms = (time.perf_counter() - start) * 1000

        if index >= 5:  # Exclude initial warm-up measurements
            times_ms.append(elapsed_ms)

        print(
            f"Frame {index + 1}: {elapsed_ms:.1f} ms; "
            f"faces: {len(faces)}"
        )
finally:
    camera.release()

if times_ms:
    print("Average ms:", statistics.mean(times_ms))
    print("Median ms:", statistics.median(times_ms))
    print("Maximum ms:", max(times_ms))
    print("Approximate checks/sec:", 1000 / statistics.mean(times_ms))
```

This measures model processing time per frame. It is not a complete end-to-end latency measurement. The exact InsightFace initialisation arguments should be checked against the installed version.

## 20.6 Usability evaluation

The original brief proposed:
- Interviews with approximately 3–5 caregivers or clinicians.
- A usability test with approximately 10–20 volunteers.
- The System Usability Scale (SUS) plus custom questions.
- Questions about enrolment ease, cue comfort, audio comfort, trust, and perceived usefulness.

These are suggested sample sizes and activities. They have not been conducted.

# 21. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Wrong identity announced | Conservative threshold, temporal confirmation, uncertain state, test false acceptance |
| Poor lighting or angle | Image-quality gate, varied enrolment conditions, honest limitations |
| Slow inference | Lower input size, reduce recognition frequency, benchmark model choices |
| Camera or model failure | Do not announce; show a clear system status and use laptop fallback |
| Headset discomfort | Short seated demo; headset is demo-only |
| Privacy objections | Closed set, consent, no unknown-face storage, deletion, local processing |
| Similar projects already exist | Acknowledge prior art; focus on personalisation and evidence |
| Scope creep | MVP priorities and feature freeze |
| Demo failure | Backup video, spare cable, offline setup, laptop-screen display |
| Ethics concerns | Adult volunteers for initial technical tests; formal approval before patient research |
| Audio blocks the loop | Separate speech playback from camera processing |
| Data exposure | Encrypt biometric data, protect keys, restrict dashboard access |

# 22. Demonstration and five-minute pitch

## 22.1 Five-minute structure from the original brief

| Time | Content |
|---|---|
| 30 seconds | Emotional hook: a familiar person enters, but the wearer struggles to recall who they are |
| 45 seconds | Problem and why existing reminders may be inconvenient |
| 60 seconds | Explain Life Cards, adjustable cues, and conservative recognition |
| 90 seconds | Live demo |
| 45 seconds | Technical and usability evidence |
| 30 seconds | Privacy, ethics, and limitations |
| 30 seconds | Future roadmap and potential collaborators |

## 22.2 Suggested live demonstration

1. Show the caregiver adding a consenting volunteer.
2. Add a Life Card.
3. Show an enrolled person being recognised.
4. Deliver a short cue.
5. Change from Level 3 to Level 1 and demonstrate the shorter reminder.
6. Turn off the voice greeting and show text-only or no audio.
7. Show an unregistered volunteer and demonstrate silence.
8. Demonstrate a poor-quality/uncertain example if reliably reproducible.
9. Show the privacy and deletion controls.
10. Display the actual results table.

Do not stage a misleading demonstration in which an untested or fabricated result is presented as measured performance.

## 22.3 Suggested core pitch

> Personal Memory Cue Glasses is a proposed assistive system for people with early-stage Alzheimer's. It uses a camera and a local face-recognition model to recognise a small group of consented, familiar people. Instead of displaying only a name, it retrieves a caregiver-prepared Life Card containing a preferred name, relationship, and optional personal cue. The system has adjustable reminder levels and is designed to remain silent when recognition is uncertain. Our prototype demonstrates the recognition-to-reminder workflow using a webcam and laptop. It is not a medical device, and our initial testing uses consenting adult volunteers rather than patients.

# 23. Judge questions and suggested answers

**Q: Is this new?**  
A: Face-recognition memory aids and smart-glasses concepts already exist. We are not claiming to have invented facial recognition. Our intended differentiation is caregiver-authored Life Cards, adjustable cue levels, optional family voice, conservative silence when unsure, local privacy controls, and transparent evaluation.

**Q: Why use a VR headset?**  
A: It is a demonstration display, not the proposed everyday product. The actual direction is lightweight glasses or an audio device connected to a phone. The laptop screen is the fallback.

**Q: What if the system identifies someone incorrectly?**  
A: The design uses image-quality checks, a calibrated acceptance threshold, repeated-frame confirmation, and an uncertain state. We report false matches and do not claim perfect recognition.

**Q: How is privacy protected?**  
A: The intended design is a closed set of consented identities with local processing, no stranger lookup, no unknown-face storage, protected embeddings, consent withdrawal, and deletion. Embeddings remain biometric information and require protection.

**Q: Have you tested it on people with Alzheimer's?**  
A: No. The initial prototype uses consenting adult volunteers for technical evaluation. Testing with people with dementia would require appropriate formal ethics approval and oversight.

**Q: Can it help people in later stages?**  
A: The initial concept targets early-stage use and is not validated for later stages. Later-stage use would require research with appropriate oversight and direct input from affected people and caregivers.

**Q: Does it restore memory?**  
A: No. It provides contextual reminders; it does not restore memory or treat the disease.

**Q: What is the business model?**  
A: It is unresolved. Potential directions could include partnerships with charities, assistive-technology organisations, or licensing, but any commercial pathway must address model licences, platform approval, privacy law, affordability, and clinical evidence.

# 24. Longer-term product roadmap

Potential future steps:

1. Port recognition to a smartphone connected to compatible glasses.
2. Investigate open-ear audio and hearing-aid compatibility.
3. Check platform developer policies and obtain any required permissions before face-identification functionality is used.
4. Improve testing diversity: lighting, age, skin tone, accessories, cameras, and environments.
5. Co-design with people living with dementia and caregivers.
6. Obtain ethics approval for any clinical or patient research.
7. Add multilingual text and voices.
8. Consider additional features only after the core system has been validated.

Potential collaborators identified in the original brief:
- Dementia charities and societies.
- University research groups.
- Assistive-technology and health-technology organisations.
- Innovation programmes such as the Longitude Prize on Dementia.

These are potential collaborators, not existing partnerships.

## 24.1 Meta platform considerations

The original brief discussed Meta's Wearables Device Access Toolkit as one possible way for a phone application to connect with compatible glasses. It also noted platform policy restrictions around identifying people by faces or voices and the possibility that an accessibility use case may require prior approval.

Do not assume the platform will allow this use case. Re-check the current developer documentation, supported devices/countries, availability, and Acceptable Use Policy before relying on it. The prototype should remain independent of any single glasses manufacturer.

# 25. Eight-hour hackathon feasibility assessment

A later conversation considered whether the project could be built in approximately eight hours for a hackathon theme described as **“Real World Impact.”**

## 25.1 Verdict

The complete Personal Memory Cue Glasses product is not realistic to build from scratch in eight hours. It includes camera integration, model installation, face enrolment, recognition, threshold calibration, temporal logic, Life Cards, audio, dashboard, privacy, and possibly VR display.

A reduced proof-of-concept may be possible if the team can get the model and webcam working early, or if some code already exists.

## 25.2 Eight-hour mini prototype

A reduced project called **Memory Cue Mini** could include:

1. Register one or two consenting volunteers.
2. Capture webcam frames.
3. Detect faces and generate embeddings.
4. Compare against enrolled identities.
5. Display the person's name and relationship for a reliable match.
6. Remain silent for unknown or uncertain faces.

Exclude VR, advanced dashboard, visit tracking, multiple languages, family voice recordings, and complex settings.

## 25.3 Aggressive eight-hour schedule

| Time | Task |
|---|---|
| 0–1 hour | Environment, packages, webcam test |
| 1–2.5 hours | Face detection and model test |
| 2.5–4 hours | Enrolment and matching |
| 4–5 hours | Unknown/uncertain logic and simple Life Card |
| 5–6 hours | Visual or audio reminder |
| 6–7 hours | Test, debug, and handle failure cases |
| 7–8 hours | Demo script, slides, and backup recording |

This is an aggressive schedule, not a guarantee. Package installation, model download, CPU performance, and debugging may consume substantial time.

## 25.4 When to keep or drop the idea

Keep Memory Cue Mini if face recognition already works or can be made to work in the first part of the hackathon.

Switch to a simpler idea if model installation or recognition is still failing after the initial setup window. Do not spend the entire hackathon trying to make the heaviest component work.

# 26. Alternative ideas discussed for the “Real World Impact” theme

Four alternative concepts were discussed as options better suited to an eight-hour build. These are proposals, not completed projects.

## 26.1 FieldSignal — offline-first disaster reporting and coordination

**Problem:** During a disaster, collecting accurate incident information and sharing it with response teams can be difficult. The discussion referred to Nepal disaster-preparedness and response material that described information-management and coordination challenges.

**Concept:** A community volunteer submits an incident report containing incident type, location, severity, photo, affected households (clearly labelled as an estimate), and required resources. Reports are stored locally when offline and synchronised when connectivity returns.

**Possible MVP features:**
- Incident reporting form.
- Local report storage.
- Dashboard listing reports.
- Incident location on a map.
- Status updates (new, reviewed, assigned, resolved).
- Offline queue and later synchronisation, if time permits.
- Basic resource inventory as an optional extra.

**Suggested stack:** Flask, SQLite, HTML/CSS/JavaScript, Leaflet, browser IndexedDB.

**Why it was recommended:** Clear users and workflow, meaningful disaster-response relevance, and no need for heavy AI. It may be a stronger eight-hour build than the full glasses project.

**Safety boundary:** Present it as a community reporting and coordination prototype, not an official emergency dispatch, emergency warning, or rescue-routing system. A demo must not imply that reports are verified or that emergency responders are actually receiving them.

## 26.2 AccessAble — accessible public information

**Problem:** Public websites and service information can be difficult to use for people with disabilities or people who need simpler presentation. The discussion referenced accessibility assessments in Nepal.

**Concept:** A focused interface that makes one selected public-service information source easier to use.

**Possible MVP features:**
- Larger text controls.
- High-contrast mode.
- Keyboard-friendly navigation.
- Text-to-speech.
- Simplified explanations.
- A curated Nepali/English guide for one service.

**Suggested stack:** Flask or static HTML/CSS/JavaScript, browser speech features or a local TTS engine.

**Why it was recommended:** Very feasible in eight hours and easy to demonstrate by comparing the original information experience with the accessible version.

**Safety boundary:** Do not imply that an accessibility overlay fixes every source website or that simplified legal/public-service wording is authoritative. Clearly identify the source and date of information.

## 26.3 CleanWard — community waste reporting and management

**Problem:** Municipal waste management is a continuing challenge in parts of Nepal. The discussion referred to a historical Nepal waste-management baseline survey; it should not be represented as a current measurement without verification.

**Concept:** Residents report overflowing bins, illegal dumping, missed collection, or waste around public spaces. Reports appear on a ward-level dashboard and can be assigned, updated, and marked resolved with evidence.

**Possible MVP features:**
- Report form with description, photo, and location.
- Dashboard with report status.
- Assignment to a responsible group.
- Status history.
- Confirmation photo or resolution note.

**Suggested stack:** Flask, SQLite, HTML/CSS/JavaScript, Leaflet.

**Why it was recommended:** A complete workflow can be shown in a short time, and impact can be measured through reports logged and resolved in a pilot.

**Safety boundary:** Do not claim official municipal adoption or actual collection operations unless a municipality has agreed to participate.

## 26.4 Sahayak — simple-language public-service assistant

**Problem:** People can struggle to understand complex public-service instructions and required documents.

**Concept:** A focused assistant explains one or two selected public services using verified, curated information. It provides a checklist, steps, where to apply, and common questions in Nepali and/or English.

**Possible MVP features:**
- Service selection.
- Curated question-and-answer content.
- Document checklist.
- Step-by-step instructions.
- Nepali/English switching.
- Optional text-to-speech.

**Suggested stack:** Flask, SQLite or JSON data, HTML/CSS/JavaScript. A general LLM API is not required for the MVP; curated rules may be more reliable.

**Why it was recommended:** Very feasible and easy to demo, provided the information is carefully verified.

**Safety boundary:** It is an information assistant, not an official government service, legal authority, or substitute for confirming requirements with the relevant office.

## 26.5 Comparison from the discussion

| Idea | Perceived impact | Eight-hour feasibility | Main technical risk |
|---|---|---|---|
| Full Memory Cue Glasses | High | Low | Recognition integration and reliability |
| Memory Cue Mini | High potential | Low–moderate | Face model setup and false matches |
| FieldSignal | High | High | Offline synchronisation and map integration |
| AccessAble | High | Very high | Ensuring the information and accessibility features are genuinely usable |
| CleanWard | High | High | Location/report workflow and real-world adoption |
| Sahayak | High | Very high | Accuracy and freshness of public-service information |

These are subjective hackathon assessments, not measured scores.

## 26.6 Recommendation from the hackathon discussion

- Choose Memory Cue Mini if recognition code is already working.
- Choose FieldSignal for a strong combination of practical impact and an achievable working workflow.
- Choose AccessAble if the team needs the safest path to a polished eight-hour demonstration.
- Choose CleanWard or Sahayak if the team has a clear local use case and can verify the information or workflow.

A hackathon project should prioritise one complete, tested user journey over many incomplete features. Demonstrate a real problem, a working solution, and credible evidence. Do not exaggerate deployment, partnerships, or social impact that has not happened.

# 27. Current recommendations and open questions

## 27.1 Recommendations for the full Personal Memory Cue Glasses project

1. Keep the name “Personal Memory Cue Glasses” as a working title; it foregrounds the human benefit rather than only the face-recognition technology.
2. Build the laptop/webcam pipeline before attempting VR.
3. Use a closed set of consented people only.
4. Treat camera-view selection as different from actual eye-gaze tracking.
5. Benchmark model choices on the i5-6300U instead of assuming a model will be fast enough.
6. Begin with CPU execution and a modest camera input size.
7. Process recognition less frequently than camera display, and measure the resulting responsiveness.
8. Make unknown and uncertain results silent.
9. Do not call a detector confidence score an identity probability.
10. Use parameterised SQL queries and protect biometric data.
11. Keep visit tracking out of the MVP unless a specific need is justified.
12. Include wearer control and consent withdrawal.
13. Test on adult volunteers only unless formal research approval exists.
14. Report actual errors and limitations.
15. Check the current licences of pretrained models and any hardware-platform policies before commercial or public deployment.

## 27.2 First technical milestone

Before building the whole application, make a separate benchmark program that:

1. Opens the webcam.
2. Displays the video.
3. Detects faces.
4. Generates embeddings.
5. Prints processing time and number of detected faces.
6. Monitors CPU and memory usage.

Only after this works should the project add enrolment, matching, Life Cards, speech, and dashboard components.

## 27.3 Open questions

- Is the current immediate goal a one-month project or the current eight-hour hackathon?
- How many team members are available, and what can each person code?
- Is any face-recognition code already working?
- Which webcam is available: USB or built-in?
- Which exact Python version is installed in the virtual environment?
- Which InsightFace model package can be legally used for the intended purpose?
- What real recognition latency and memory usage does the laptop achieve?
- Is the VR headset available, and what display connection does it support?
- What is the intended wearer-control mechanism?
- Which language(s) should the reminder support?
- Has any caregiver or potential user reviewed the Life Card concept?
- What local laws and ethics requirements apply before any real-world test or deployment?

---

# 28. Original project references

The original project brief included the following references. They are preserved here as the source list from that document; individual claims should be rechecked against the source before use in a formal presentation or report.

1. **Smart Glasses for Facial Recognition and Memory Assistance in Alzheimer's care**, Alzheimer's & Dementia 2025 abstract:  
   https://pmc.ncbi.nlm.nih.gov/articles/PMC12741321/

2. **MemoLens**, Georgia Tech:  
   https://hg.gatech.edu/media/675458

3. **CareYaya MedaCareLLM:**  
   https://hitconsultant.net/2024/10/29/careyaya-unveils-ai-powered-smart-glasses-to-assist-dementia-patients  
   **3b.** https://aibusiness.com/health-care/ai-powered-smart-glasses-launched-to-assist-dementia-patients

4. **Concept development of real-time face recognition and memory support for Alzheimer's**, Tec de Monterrey:  
   https://research.tec.mx/vivo-tec/display/AcademicArticleSCO_105013465367

5. **Technology-based social memory aids and the Social Support Aid:**  
   https://pmc.ncbi.nlm.nih.gov/articles/PMC9957785

6. **Longitude Prize on Dementia**, Alzheimer's Society:  
   https://www.alzheimers.org.uk/longitude-prize

7. **VR feasibility and tolerance in older adults:**  
   7a. https://pmc.ncbi.nlm.nih.gov/articles/PMC6974513  
   7b. https://pmc.ncbi.nlm.nih.gov/articles/PMC7618012  
   7c. https://pmc.ncbi.nlm.nih.gov/articles/PMC10394641

8. **Technology for dementia care: what would good technology look like, from carers' perspectives:**  
   https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10725604/

9. **Wearable aesthetics and user-centred design in dementia technology:**  
   9a. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12591609/  
   9b. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8581127/  
   9c. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5168821/

10. **Meta facial-recognition / Name Tag privacy coverage:**  
    10a. https://www.macrumors.com/2026/02/13/meta-facial-recognition-smart-glasses/  
    10b. https://www.malwarebytes.com/blog/privacy/2026/06/metas-face-recognition-code-raises-new-concerns-about-smart-glasses  
    10c. https://www.pymnts.com/news/wearables/2026/meta-faces-lawsuit-over-smart-glasses-facial-recognition/  
    10d. https://www.eff.org/deeplinks/2026/06/victory-meta-strips-facial-recognition-code-smart-glasses-app-after-public-outcry

11. **Meta Wearables developer documentation:**  
    11a. https://wearables.developer.meta.com/docs/develop/dat/build-overview/  
    11b. https://wearables.developer.meta.com/acceptable-use-policy/  
    11c. https://developers.meta.com/wearables/faq/  
    11d. https://github.com/facebook/meta-wearables-dat-ios

12. **Qualcomm and Snapdragon glasses hardware:**  
    12a. https://www.qualcomm.com/xr-vr-ar/device-finder/meta-ray-ban-display  
    12b. https://heise.de/-10439723

13. **Audio explainers (manufacturer sources):**  
    https://shokz.com.au/blogs/guides/how-bone-conduction-works  
    https://www.bose.com/stories/air-conduction-vs-bone-conduction  
    https://www.soundcore.com/blogs/earbuds/bone-conduction-vs-open-ear-headphones

## Additional technical documentation discussed

- Python tutorial: https://docs.python.org/3/tutorial/
- Python virtual environments: https://docs.python.org/3/library/venv.html
- OpenCV documentation: https://docs.opencv.org/
- OpenCV video guide: https://opencv.org/reading-and-writing-videos-using-opencv/
- NumPy quickstart: https://numpy.org/doc/stable/user/quickstart.html
- InsightFace Python package: https://github.com/deepinsight/insightface/tree/master/python-package
- InsightFace model documentation: https://github.com/deepinsight/insightface/tree/master/model_zoo
- ONNX Runtime Python guide: https://onnxruntime.ai/docs/get-started/with-python.html
- ONNX Runtime Python API: https://onnxruntime.ai/docs/api/python/api_summary
- Python SQLite documentation: https://docs.python.org/3/library/sqlite3.html
- Flask quickstart: https://flask.palletsprojects.com/en/stable/quickstart/
- Flask documentation: https://flask.palletsprojects.com/en/stable/
- pyttsx3 documentation: https://pyttsx3.readthedocs.io/en/latest/

---

# Final project summary

Personal Memory Cue Glasses is a proposed assistive system that recognises a small group of consented familiar people and provides caregiver-prepared contextual reminders. Its core is the connection between a face-recognition pipeline, Life Card database, conservative decision engine, and accessible audio/visual output.

For the current laptop (Intel Core i5-6300U, 2 physical cores / 4 threads, 8 GB RAM, Intel HD Graphics 520, and previously reported 256 GB SSD), a modest CPU-based prototype is worth attempting. High-performance continuous recognition and demanding VR rendering should not be assumed. The first step is a real benchmark of camera capture, face detection, embedding generation, and latency.

For an eight-hour “Real World Impact” hackathon, the complete glasses project is too risky from scratch. A reduced Memory Cue Mini may be possible if face recognition is already working. Otherwise, FieldSignal or AccessAble offers a more reliable path to a complete demonstration, with CleanWard and Sahayak as other practical alternatives.

The project should be judged by the quality of its working workflow, the honesty of its testing, the dignity and control it gives the wearer, and the evidence that the prototype addresses a real need—not by how many AI features it claims to contain.
