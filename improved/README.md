# Code written from the paper: "Estimating the Impact of 'Humanizing' Customer Service Chatbots" (Schanke, Burtch and Ray, 2020)

What this is, how it was checked and what it does not do: [../IMPROVEMENT-REPORT.md](../IMPROVEMENT-REPORT.md).

- `code/run_all.py`, `code/chain.py`: the sample (window, first conversation of each customer, conversion from the shipping labels, treatment
  count, cash offer) and the two columns of Table 4 with HC1 robust standard errors.
- `code/settings.json`: every open choice as a switch, with its place in the paper, and the column names of the inputs.
- `test/make_fake.py`: made-up files of the expected shape and the generator's own answer. `test/run_tests.py`: the checks and the planted errors.
  `test/targets.tsv`: the printed targets of the paper, read only by the tests. `test/RESULTS.txt`: planted errors and whether each was caught.
- `log/frozen.txt`: the note written before any code was run.
- `out/checks.txt`, `out/choices.tsv`: the checks on made-up files and the switches used.
- `inputs/`: the sources and the layout of the two input files. No data.
