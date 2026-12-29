# Improvement of "Estimating the Impact of 'Humanizing' Customer Service Chatbots" (Schanke, Burtch and Ray)

Marketing Science Institute working paper 20-134, 2020 (journal version: Information Systems Research 32(3), 2021).

**What was improved, and how it was checked: see the report, [IMPROVEMENT-REPORT.md](IMPROVEMENT-REPORT.md).**

This repository holds one improvement made by the census of quantitative analyses of AI and the US economy: Python code, written from the paper
by the census project, that goes from the chatbot's conversation records and shipping labels to both columns of Table 4 (the linear
probability models of conversion on the number of human-like features). It has never been run on the authors' data. It was tested on made-up
files only, which give numbers that mean nothing about the study. Everything is in `improved/`. It holds none of the authors' materials and no data.

## Where to get the original materials

- **The paper**: https://msi.org/working-papers/estimating-the-impact-of-humanizing-customer-service-chatbots (working paper), and
  https://doi.org/10.1287/isre.2021.1015 (journal article). The authors published no code and no data. Section 2 of the report lists the places searched.
- **The conversation records and shipping labels** of the retailer's Facebook chatbot: private, held by the authors and the retailer. Access would
  have to be asked of the authors. `improved/inputs/README.txt` gives the layout the code expects.

## Running

Python 3 with pandas and numpy; the tests also need statsmodels. From `improved/`:

    python3 test/make_fake.py fake --seed 11       # made-up files of the expected shape
    python3 code/run_all.py fake --out out         # the chain; with the authors' files, give their folder instead
    python3 test/run_tests.py --planted            # tests on made-up files and the planted errors, a few minutes

Every choice the paper leaves open is a switch in `improved/code/settings.json`, with its place in the paper; change one with
`--set name=value`. The column names of the input files are set there too.
