# TeaVision Agent Guide

## Scope
- Applies to the entire repository.
- Goal: make safe, reproducible Android changes with clear verification.

## Instruction Priority
1. System instructions
2. Developer instructions
3. This `AGENTS.md`
4. User request
- If two rules conflict, follow the higher-priority rule and note the conflict briefly.

## Project Defaults
- Build debug APK: `.\gradlew.bat :app:assembleDebug`
- Unit tests: `.\gradlew.bat :app:testDebugUnitTest`
- Instrumented tests: `.\gradlew.bat :app:connectedDebugAndroidTest`
- Lint: `.\gradlew.bat :app:lintDebug`
- Clean: `.\gradlew.bat clean`

## Skill Trigger Rules
- Use a skill when the user names it directly (for example: `skill-installer`, `slides`, `spreadsheets`, `skill-creator`).
- Also use a skill when the task clearly matches its purpose:
  - install/list skills -> `skill-installer`
  - create/update a skill -> `skill-creator`
  - build/edit a slide deck -> `slides`
  - build/edit a workbook -> `spreadsheets`
- If unclear, proceed without a skill and state why in one line.

## Assumptions
- Assume safe defaults when risk is low and behavior is predictable.
- Ask the user only when a wrong assumption could cause data loss, security exposure, or major rework.
- State critical assumptions before making broad or irreversible changes.

## Security Rules
- Never print secrets, tokens, private keys, or full credential values.
- Do not commit `.env`, keystores, signing configs, or local machine secrets.
- Redact sensitive values in logs and output snippets.
- Avoid copying raw external content into source without attribution or license clarity.

## Review Response Template
- Severity: `Critical | High | Medium | Low`
- Location: `path:line`
- Issue: one-sentence behavior/risk
- Fix: concrete patch direction
- Test gap: what test should exist

## Large Change Protocol
1. Plan: summarize scope, risks, and touched files.
2. Implement: make incremental edits in focused commits/patches.
3. Verify: run relevant build/tests/lint commands.
4. Report: list files changed, test results, and remaining risks.

## Before Finishing Checklist
- Confirm requested behavior is implemented.
- Run at least one relevant verification command (or state why not possible).
- List changed files.
- Note risks, edge cases, or follow-up tasks.
