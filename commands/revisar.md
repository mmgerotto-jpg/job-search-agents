---
description: "Senior-recruiter review: the revisor agent reads the package and returns AVANÇA, DÚVIDA or DESCARTA with at most three adjustments. Runs after the construtor and before the auditor."
argument-hint: "<role folder>"
---

Folder: $ARGUMENTS

1. Confirm the folder has a resume (`.pdf`) and `Triagem.md`. Without them, stop and say what is missing.
2. Call the `revisor` agent with the folder path. It writes `Revisao.md` and returns the verdict.
3. Show the human the verdict and the adjustments. **Do not apply the adjustments without the human's ok.**
4. If the human approves, pass the adjustments to the `construtor`, then run the `auditor` (`sistema/auditar.py "<folder>" --gravar`). Sending is always the human's.
