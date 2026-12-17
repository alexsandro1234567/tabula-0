# Rules

## Prizes and awards

This is a **zero-prize** Community Competition. No cash prizes, kudos, medals, travel support or other awards are offered. The public and private leaderboards exist for learning, benchmarking and recognition only.

## Eligibility and participation

- Participation is open to anyone with a Kaggle account who agrees to Kaggle's Terms of Service and these rules.
- Teams and team merges follow Kaggle's standard defaults for Community Competitions unless announced otherwise by the host.
- You may use public tools, libraries, papers, discussions and code. Sharing your code and notebooks in the competition is encouraged.
- The test ground truth and any private competition data may not be accessed, reconstructed, leaked or used except through Kaggle's official scoring interface.
- Do not attack or disrupt Kaggle infrastructure or scoring, automate leaderboard probing, or use multiple accounts to manipulate the leaderboard.

## Data and submissions

- Participant data consists of `train.csv` (labeled examples) and `test.csv` (feature-only test rows) on the Data tab. No external data is required.
- Submit a CSV with columns `id,target` in the same format as `sample_submission.csv`. Include every row of `test.csv` exactly once, do not add extra IDs, and give each `target` as a binary string of the same length as the row's `query`.
- Each row is scored by exact match of the whole predicted output string against the hidden target. Partial matches receive no credit for the row. See the Evaluation page for details.
- The public leaderboard is computed on the Public subset of the hidden solution rows; the private leaderboard is computed on the Private subset and determines the final ranking. Standard Kaggle submission limits apply.

## Changes and liability

- The host may correct metadata, formatting errors or other clearly unintended defects without changing the task.
- This is a community-run educational competition on Kaggle. Kaggle's standard Community Competition terms apply; the host is solely responsible for the competition content and any communication about it.
- The competition is provided as-is for research and educational purposes, without warranties of any kind.
