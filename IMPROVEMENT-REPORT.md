# Improvement report: humanizing customer service chatbots, code from the paper

| | |
|---|---|
| Study | Estimating the Impact of "Humanizing" Customer Service Chatbots |
| Authors | Scott Schanke, Gordon Burtch and Gautam Ray, 2020 (journal version: Information Systems Research 32(3), 2021) |
| Version used | Marketing Science Institute working paper 20-134, dated 9/9/2020, with Appendices A to D (https://msi.org/working-papers/estimating-the-impact-of-humanizing-customer-service-chatbots) |
| Census score before | 2 of 6: method described in detail (a field experiment with 323 customers of a clothing retailer, with the treatments, the outcome and the regression stated); no code or data published |
| Census score after | 3 of 6: code of the census project written from the paper, from the chatbot's conversation records to Table 4, tested on made-up files; mark "our code, never run on the authors' data" |
| Date | 29 December 2026 |
| Done by | Claude Opus, under the census project's improvement protocol |
| Cost | 4.47 dollars at API list prices: 2.17 for the searches, the code and its checks and 2.30 for the second check and this repository |

## 1. Summary
The authors published neither code nor data, and the data (the conversations of a retailer's chatbot) are private.
This repository adds code that goes from the records the paper describes to both columns of Table 4, with every choice the paper leaves open as a named switch.
The new score says the analysis can now be run by anyone who holds the data; it has never been run on the authors' data, so no number of the study is confirmed.

## 2. What the authors published
The working paper and the journal article, with four appendices of tables (multicollinearity, estimator choice, randomization checks, individual treatments). No code, no data.
Searched on 29 December 2026: GitHub repositories by title and by the second author's account (nothing of the authors; one student thesis on a different experiment), GitHub code, DataCite, Crossref (no link to data or software), OpenAlex (a preprint on SocArXiv, not opened because OSF refuses the census project's network), Zenodo (nothing), and the journal's supplement page (refused the script).
The census project's first look (25 December 2026) also searched OSF, Harvard Dataverse, openICPSR and Hugging Face, with no package found.

## 3. What was improved
`code/` holds the chain. It reads the conversation log and the shipping-label records, keeps conversations that started from 16 November to 31 December 2018, keeps each customer's first conversation, marks a conversion when a shipping label was issued in that conversation, counts the three human-like features, builds the cash offer as the per-item offer minus the $3.50 baseline and centres it, and fits the two linear probability models of Table 4 with robust standard errors.
`code/settings.json` holds every open choice as a switch with its place in the paper. Column names are set there too, so the code can be pointed at the authors' files without editing it.
`test/` holds a generator of made-up files of the same shape, the tests, and the printed targets of the paper (`test/targets.tsv`, read only by the tests).
`log/frozen.txt` is the note written before any code was run: the main number, the match rule, the choices and the tests that must fail.

## 4. How it was checked
On made-up files from three seeds, the sample (count, the kept conversations, conversions and treatment counts) equals the generator's own answer, and every coefficient, standard error, R-squared and F statistic equals a second computation with a different library, to less than 0.000005. A fourth set adds four rows half an hour from each end of the window in Central time, one of them with a shipping label issued after the window closed. 155 of 155 checks passed.
Eleven planted errors were each applied to a copy of the code; all eleven fail the checks: keeping the last conversation instead of the first, keeping repeated conversations, the date window in UTC, labels joined on the customer instead of the conversation, label reprints not collapsed, a blank offer filled in (which adds one subject, as in 323 against 324), three features coded as two or more, the offer centred over all conversations, HC0 standard errors in place of HC1, Eastern time in place of Central time, and labels counted only when issued inside the window. The last two were planted by the second check and passed every check until the rows at the ends of the window were added.
The code stops with a message on a missing file, a blank feature flag, and (when asked) a blank offer. A run from a clean copy gave identical files.
Arithmetic on printed values: the Table 3 means of the three features add up to the printed mean count, and the printed conversion share is 27 of 323. The printed F degrees of freedom, (4, 319) and (7, 316), fit 324 observations under the usual rule, not 323 (see section 6).
A second check by a separate agent wrote its own version of the sample and the regression from the paper and the note written before the build, and ran it on the same made-up files before reading this code. Its sample was the same set of conversations and conversions, and its coefficients and standard errors agreed with ours to the sixth decimal. It added the switch `window_before_first` and the rows at the ends of the window. The output on the made-up files did not change.

## 5. What it does not do
It does not give any number of the study. Made-up files give numbers that mean nothing.
It does not show that the authors' Table 4 can be reached: that needs their data.
It does not cover the second field experiment (546 customers), the manipulation checks, the randomization check of Table 6, or the appendices.
The chatbot itself (built by the authors on DialogFlow) is not rebuilt.

## 6. Choices the paper does not state
- Repeated conversations: each customer's earliest conversation in the window is kept (page 14 says later ones are left out; how many were left out is not printed). The paper does not say whether a conversation before 16 November counts as a customer's first. Switch `window_before_first` (default: the window comes first; the alternative takes each customer's first conversation ever, then the window).
- Window and time zone: 16 November to 31 December 2018 inclusive, in Central time (the stores are in Iowa and Minnesota); the paper names no time zone. Switch `time_zone`.
- Conversion: a shipping label issued in the kept conversation, reprints counted once. Switch `conversion_scope` (alternative: in any conversation of the customer).
- Cash offer: per-item offer minus $3.50, centred on the regression sample. Table 3 prints a mean of -0.02, which suggests Table 3 shows it before centring. Switch `centre_on`.
- 323 against 324: Table 4 has 323 observations and Table 6 has 324. One reading, not stated by the authors: one customer with no recorded offer enters Table 6 (which does not use the offer) and not Table 4. The code drops a blank offer and reports how many it dropped. Switch `missing_offer`. The printed F degrees of freedom fit 324 under Stata's rule, so the printed numbers do not settle this.
- Standard errors: HC1, the "robust" option of Stata (the paper names no software; Table 6 uses Stata's terms). Switch `se_type`.
- When a group has no conversion at all, the robust F is not defined and the code reports none.
All switches are listed in `out/choices.tsv` and explained in `log/frozen.txt`.

## 7. How to get the data
The conversation records and shipping labels belong to the authors and the retailer. They are not public. Access would have to be asked of the authors. Nothing was obtained in this improvement. The repository holds no data.

## 8. How to run it
Python 3.11 with pandas 2.2 and numpy 1.26; the tests also use statsmodels 0.14. From the folder `improved/`:
- Made-up files: `python3 test/make_fake.py fake --seed 11`
- The chain: `python3 code/run_all.py <inputs folder> --out out` (a switch can be changed with `--set se_type="HC0"`)
- The tests and the planted errors: `python3 test/run_tests.py --planted`

## 9. Files
`IMPROVEMENT-REPORT.md`: this report. `README.md`: what this is, where the materials are, how to run it.
`improved/`: `code/` (chain and settings), `test/` (generator of made-up files, tests, printed targets, planted-error results), `log/frozen.txt` (the note written before any code was run), `out/` (`checks.txt` and `choices.tsv`), `inputs/` (sources and the layout the code expects; no data). The authors published no files, and none are here.
