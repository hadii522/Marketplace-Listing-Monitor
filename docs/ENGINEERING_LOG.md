# Engineering log

Release review: 9 December 2026. Original project folders are preserved.

| Problem                                                               | Fix                                                                                 | Verification                                        |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------- |
| New items were marked seen before a notification succeeded            | Persist only after successful delivery; failed items remain eligible                | Failed-send/restart and duplicate tests             |
| Corrupt state silently reset delivery history                         | Fail explicitly on corrupt persisted state                                          | Corrupt-state test                                  |
| Empty HTML debug logging referenced a misspelled variable             | Corrected data_testid variable                                                      | Empty parser test                                   |
| Constructor contacted Telegram and error text could reveal token URLs | No constructor I/O; redact request exceptions; use plain text notification payloads | Network-free construction and token-redaction tests |

## 9 December 2026 — Hiring-readiness fixes

| Problem                                    | Fix                                                            | Verification                                        |
| ------------------------------------------ | -------------------------------------------------------------- | --------------------------------------------------- |
| Five empty polls stopped normal monitoring | Separate empty success from failed request/unrecognized markup | Seven-idle-cycle regression; ten tests              |
| Listing URLs hard-coded to Austrian host   | Use configured host and reject external-host links             | Positive HTML parser and cross-host rejection tests |

Missing location metadata remains unknown; the parser no longer guesses a city from capitalized title text.
