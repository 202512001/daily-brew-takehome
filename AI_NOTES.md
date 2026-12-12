# AI notes

Three genuine implementation issues were caught and corrected during this build:

1. A patch attempted to add the validator under a directory that did not exist. The patch tool reported the missing parent; the directories were created first and the script/tests were added in a separate patch.
2. The first mobile screenshot exposed horizontal overflow from the header tagline and offer controls. The 375 px screenshot made it visible; the tagline was hidden at the mobile breakpoint and the offer text now wraps.
3. Visual review showed inline product theme colors overrode dark-mode contrast, the fixed simulated-date chip overlapped the sticky bar, and initial headless captures had a wider CSS viewport than their 375 px bitmap. The first DevTools capture helper also mishandled fragmented WebSocket replies. Product colors now use separate dark-mode-aware theme variables, the chip is in normal page flow, and final mobile screenshots use Chrome device emulation with `innerWidth` and `scrollWidth` both verified at 375; the capture helper now reads complete messages.

No decision against an AI suggestion occurred during this session, so there is no user decision to record in that category. The implementation choices made are listed in `decisions-draft.md`.
