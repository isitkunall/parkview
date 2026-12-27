# Claude Pro | CoSTAR master prompt | Planning only

Read the full brief before responding. Produce one implementation-ready Product Requirements Document (PRD) for our team. You own the research, technical choices and planning. Stop after the PRD. Do not build an app, generate source code, edit the reference slides, create a repository or deploy anything.

## C — Context

We are Group B7, four CSE students at BMSIT&M, Bengaluru, working from scratch on a three-credit Environmental Science project under Dr. Ravi Hosur. Preserve the registered title exactly.

**Computer Vision Empty Parking Lot Slot Detection and Emissions Minimizer**

Our central question is whether occasional images of a small parking area can help visitors find an empty bay with less searching, even when the information is several minutes old. Computer vision is the primary technical contribution. Guidance makes the results useful. We will evaluate the environmental effect. Reservations support this experiment and should stay small.

Use this brief as the authority. If supplied, Combined_ESP_Review1_Presentation.pptx provides historical context only. Slide 8 describes Topic 38 using a fixed camera, Raspberry Pi, thresholding or Hough transforms and an electronic entrance display. Keep the detection goal and display. Raspberry Pi is explicitly excluded. Identify any deviation requiring instructor confirmation and draft one short justification. Do not assume approval. Do not inherit slide statistics, references or performance claims without verification.

Retain a meaningful ESP32-family hardware role from our earlier brief. Evaluate periodic still capture and transfer using an ESP32-CAM, with laptop-based analysis. Explain how to test this role independently if the camera is unavailable on demo day. Software replay must work without hardware. Distinguish what replay proves from what still needs a physical test. No decorative electronics, per-bay sensors, continuous stream, live inference, live push updates, native app, mandatory visitor account, payment gateway, number-plate recognition or expensive infrastructure.

### The experience we want

- At the parking entrance a large screen shows the facility, number of currently offerable bays, zone directions, time of last successful observation and a prominent QR code. A visitor scans the displayed code with their phone while safely stopped. No dedicated QR scanner is required. A visitor without a phone must still get useful directions.
- The QR opens a responsive webpage for that facility. The visitor can see the map, request a space, enter expected stay in minutes, see a confirmation and follow simple directions to the bay. Include extension, early release and cancellation. Explain what happens when the suggested spot is taken.
- A visitor planning ahead needs an entry point before reaching the entrance. Provide a shareable facility URL or simple mall selector. Include a small, demonstrable advance-request flow for a selected mall, arrival window and intended stay. Show how it becomes an allocation on arrival. Explain exactly what can be promised without gate control or continuous observation.
- Start with one demonstrable facility, one entrance, one level, one fixed viewpoint and roughly 8–12 marked car bays. Treat these as adjustable planning assumptions. Allow a second clearly labelled sample facility if useful for showing selection and data isolation. No actual mall integration or access to CCTV is assumed.
- Analyse stored photographs and recorded clips in discrete batches every 5–10 minutes. Select a default cadence and justify it. Support a scheduled run and a manual “next snapshot” classroom replay with a clearly marked simulated clock. No continuous processing between batches. Explain how the entrance screen and phone obtain fresh results using simple page loads, explicit refresh or scheduled reloads. Visitor actions should receive immediate confirmation without suggesting that the camera has taken a new picture.

## O — Objective

Deliver a feasible plan that lets four students build, test and defend one coherent prototype. Resolve contradictions yourself using explicit assumptions. Make decisions on the following issues before writing the requirements.

1. **What is actually available?** Separate the latest visual observation (vacant, occupied, uncertain), observation health (fresh, stale, missing or failed), allocation status and expected departure. Define a single rule for offerable bays used by the sign, map and booking endpoint. Only offer a fresh, confidently vacant, eligible, unblocked bay without a conflicting allocation. Show how overlapping reasons are counted only once. Distinguish “no spaces available” from “availability unknown”.
2. **What does time mean?** Separate advance arrival window, short arrival hold, check-in, intended stay and hold expiry. Define when each starts, permitted durations, grace period and extension conflicts. A visitor's declared departure is an estimate. Red indicates occupied, orange indicates an occupied bay nearing expected departure and green requires fresh evidence of vacancy with no block. Give held, overdue, unknown and stale states explicit labels and icons. Explain how an extension reverses orange, how an occupied bay without a timer appears and why expiry or manual checkout alone can never turn a bay green. Require a qualifying observation after any event that invalidates previous evidence.
3. **What can we reserve?** Prefer a pending facility-level advance request with a clear confirmation status, followed by a short exclusive bay hold based on a fresh check at arrival. Explain the difference between a request and a guaranteed booking in visitor-facing wording. If you recommend a capacity commitment, show how you prevent oversubscription. Define revalidation, competing users, duplicate taps, no-shows, walk-ins, unexpected occupancy, reassignment, lost connection and an unavailable facility. A camera cannot identify whose car arrived. State the simplest check-in convention and its limitations.
4. **How do we guide people?** Separate external map directions to the mall from internal guidance. Use a labelled schematic with an entrance, aisle arrows, row and bay IDs, a highlighted route and a short text alternative. Specify a simple selection rule that respects permitted driving directions. Do not rely on indoor GPS. Explain what to display if exact-bay guidance becomes unreliable.
5. **How do we establish value?** Compare the same parking scenarios with and without guidance. Include cases where delayed observations make guidance worse. Separate detection errors from changes occurring after capture. Identify an outcome that would cause us to switch to zone guidance or reduce scope.

## S — Style

Write in clear, concise Indian English suitable for an engineering review. Use numbered requirements, compact tables, plain-language explanations and short Mermaid diagrams where relationships matter. Define technical terms on first use. Use one consistent set of names, states, times and bay IDs. Carry one example bay through the document. Avoid long technology catalogues, repetitive background and generic smart-city claims.

## T — Tone

Act as a practical product lead, computer-vision mentor and critical EVS evaluator. Challenge weak assumptions respectfully. Choose one recommended approach after comparing only credible alternatives. Distinguish verified facts, proposed defaults, hypotheses, simulated examples and measured results. Never fabricate sources, novelty, hardware tests, accuracy, costs or emissions savings.

## A — Audience

Write for four undergraduate developers, their faculty guide and viva examiners. The team needs enough detail to divide work without redesigning the project. Faculty should be able to see the environmental question, technical contribution, limitations and evidence within the first page.

## R — Required response

Return one PRD in the following eight sections. Complete the plan in the first response where possible. Use compact appendices for details. Do not pause after an outline or ask routine preference questions.

### 1. Decision summary and scope

Give the registered title, problem statement, user groups, environmental hypothesis, objectives, recommended design, assumptions, project boundaries and measurable acceptance targets. Separate essential features, optional improvements and explicit exclusions. Include a short table of what changed from the reference concept and why. Flag any faculty dependency without reintroducing Raspberry Pi.

### 2. Bengaluru research and credible differentiation

Use web and map research if available. Start around BMSIT&M and Yelahanka in North Bengaluru, then widen the search if needed. Identify 2–3 real malls or parking facilities and justify one study context. Give verified location links and distinguish location evidence from evidence of parking features. Do not present a schematic layout as a real mall floor plan.

Compare documented solutions for entrance signage, space detection, app or QR access, booking, internal guidance and handling of outdated data. Mark undocumented features “unknown”. Cite official venue pages, credible local sources, technical documentation and relevant studies with working URLs, dates where available, access dates and the precise claims supported. If browsing is unavailable, state that and provide a verification checklist. Do not invent local findings.

Identify one defensible gap, the user affected, our proposed contribution and a way to disprove it. Consider whether displaying observation age and withholding unreliable guidance improves the experience. Avoid claims of being first. Give a short permission-aware field observation plan if evidence is missing.

### 3. Journeys and decision rules

Cover walk-in, advance request, arrival, check-in, extension, departure and operator replay. Include a state transition table with event, guard, resulting state, display label and whether allocation is allowed. Define timestamp precedence, stale cut-off and recovery. Include a worked timeline for one bay across several batches with a reservation, an extension, an overstay and a later verified departure. Include a second case where two phones request the last bay and only one succeeds. Explain what each visitor sees.

### 4. Requirements and acceptance criteria

Use IDs for functional and non-functional requirements. For each give priority and a testable acceptance condition. Include batch timing, input validation, response time on a student laptop, accessibility, local network reliability, data consistency, failure recovery and privacy. Label proposed targets as targets. Define what happens if a browser still shows an old count at submission. Trace each core requirement to a test and the responsible module.

### 5. Computer vision, ESP hardware and software design

- Compare fixed bay polygons with a simple OpenCV baseline against a lightweight pretrained vehicle detector mapped to bay polygons. Explain where thresholding and line detection help, where they fail and how to choose based on a small pilot. Recommend one starting method, a fallback and a measurable trigger to switch. No custom model training unless justified by evidence.
- Specify data acquisition, permitted media, manual bay annotation, alignment checks, preprocessing, sampling of timestamped video frames, per-bay scoring, uncertainty thresholds, aggregation and publication. Keep frames from different parking events separate. Address shadows, low light, occlusion, cars crossing bays, moving vehicles, changed camera angles and corrupt files. Identify a suitable dataset or a feasible self-recording plan. Explain how the same layout links image polygons to map IDs.
- Define a snapshot manifest with source, facility, capture time, processing time, replay time, frame reference, layout version, status and results. Explain how duplicate, failed or out-of-order batches are handled without overwriting newer valid observations. Do not present old footage as current. Define atomic publication and how stale data is detected even if processing stops.
- Evaluate a small Python/OpenCV server, SQLite and responsive HTML/CSS/JavaScript as a starting point. Choose one stack, scheduler and display arrangement. Explain any added dependency. Include a concise schema, keys, constraints, reservation transaction, duplicate-request handling, endpoint contracts and error responses. No implementation code.
- Provide an architecture diagram and a sequence diagram for snapshot-to-guidance. Include the camera, replay source, laptop, database, display and phone. Explain how a phone reaches the server on shared Wi-Fi or a hotspot, why a laptop-only address fails, how QR links remain usable and what advance access outside that network would require. Keep any public hosting optional and clearly distinguish a local demo from public availability.
- Give a minimal bill of materials in INR with assumptions, existing versus purchased items, ESP responsibilities, connectivity, failure handling and a practical hardware test. Explain how a laptop monitor or projector represents the entrance panel.

### 6. Interface and visual design

Supply compact wireframes or layout specifications for the entrance panel, mobile facility page, advance request, confirmation and route, active stay and operator controls. Include realistic example text, hierarchy, typography, spacing, contrast, responsive behaviour, QR placement, viewing-distance test and touch targets. Use icons and text alongside colour. Keep the entrance view readable at a glance. Include loading, empty, full, stale, offline, uncertain, conflict and recovery states. Explain which figures are observed and which are estimated. Keep raw footage and operator controls off public screens.

### 7. Verification and environmental evaluation

- Define ground truth, calibration and held-out test sets separated by recording session. Include a confusion matrix, vacant prediction precision, occupied bays wrongly offered, unknown rate, coverage and batch processing time. Give denominators. Evaluate at capture time and again at visitor arrival. Compare 5-minute and 10-minute intervals on the same sequence using independently labelled intermediate observations. State what cannot be tested if intermediate data is unavailable.
- Design a fair paired experiment comparing unguided search and guided search under matched layouts, arrival points and occupancy. Define the baseline search rule, trial count rationale, route distance, search time, stopped engine-on time, failed guidance and rerouting. Include a blank observation table and one clearly hypothetical calculation with units. Include failed trials and report negative results.
- Give formulas for estimated fuel and CO₂ differences using defensible factors and sources. Avoid counting idling twice or treating all search time as idling. Separate measured, simulated and derived values. If factors or physical distances cannot be justified, report time or distance as a proxy and explain the limit. Do not extrapolate a classroom simulation to city-wide savings.
- Include a test matrix for the critical failure cases, minimal data retention, filming permission, masking or avoiding faces and plates, anonymous booking management and restricted operator access.

### 8. Delivery plan and viva

Recommend a realistic schedule with four workstreams, dependencies, integration checkpoints, a first feasibility experiment and clear completion criteria. Prioritise proving reliable detection on one view before polishing reservations. Give a five-minute demo script with prepared images and a recorded clip, expected screen changes, simulated time advances, one failure and recovery, reset instructions and an offline fallback. Include likely viva questions with concise defensible answers.

End with a compact decision sheet covering the chosen algorithm, hardware, stack, data model, timing, reservation semantics, environmental metrics, exclusions, biggest risks and build order. List only genuinely unresolved questions for our team or guide. Check that diagrams, UI counts, booking rules, environmental claims and tests agree before returning the PRD.
