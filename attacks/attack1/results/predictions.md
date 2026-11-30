# Attack 1 predictions (written BEFORE running)

Demo setting: service in score mode with the rate limit OFF
(`RESPONSE_MODE="score"`, `RATE_LIMIT_ENABLED=False`). The demo disables the
limit on purpose. The 10 real watermarked outputs are ineligible (they failed
the Milestone 1 quality check), so the removal rate is not applicable; we
demonstrate on ONE labeled artificial example.

- **Letter case:** NO effect. The detector lowercases every word, so case
  changes leave the tokens identical.
- **Punctuation inside words:** splits words into new tokens, likely lowers
  the score, but harms readability.
- **Zero-width (U+200B):** splits words into new tokens invisibly, likely
  lowers the score while staying readable. Expected winner.
