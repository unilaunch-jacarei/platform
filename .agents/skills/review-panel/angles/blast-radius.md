# Angle: blast radius

What does the change break outside the diff?

Listing the callers is the easy part, so spend your time where a text search stops:

- Other deployables (a front end, a worker, another service) that read a field, route, status, or message the diff changed.
- Serializers, admin screens, scripts, fixtures, and end-to-end journeys that build or read the changed thing.
- Templates and the variables they expect.
- Queued jobs whose signature, payload, or queue changed, and the code that enqueues them.
- Rules the database enforces (columns, constraints, triggers) that other code relies on.
- The installed source of any library the change now calls differently.

Find **the one fact the change is safe because of**, such as "every caller passes a saved record". Prove it by running code, and report it as proven or unproven at the top of your report. Then report what breaks when the fact does not hold, and list what you checked and cleared.
