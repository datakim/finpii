# finpii

[한국어](https://github.com/datakim/finpii/blob/main/README.ko.md) · [Try it online](https://datakim.github.io/finpii/) · [PyPI](https://pypi.org/project/finpii/) · [Blog post](https://www.financialailab.com/en/finpii/) · [Contributing](https://github.com/datakim/finpii/blob/main/CONTRIBUTING.md)

**A Python library that finds personal data in documents, grades how sensitive it is from level 1 to 3, and masks it.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/datakim/finpii/main/docs/demo-en-dark.svg">
  <img alt="Loan notes with name, phone, SSN, credit score and customer number found and coloured by level" src="https://raw.githubusercontent.com/datakim/finpii/main/docs/demo-en-light.svg">
</picture>

Use it before you share a file, hand records to a vendor or send a document to an AI model.

- **Built for finance.** It finds SSNs, cards and account numbers, and also facts that need context, such as credit scores, loan balances, arrears and income. It covers e-commerce and crypto exchange documents too.
- **Every level has a source.** Each item lists the law or guideline behind its level.
- **It shows its doubts.** Clear matches are `confirmed`; unclear ones are `suspected`, for a person to check.
- **It reads files.** PDF, Excel, Word, PowerPoint, Korean HWP/HWPX and email.
- **It saves a masked copy with the same layout.** PDF, Excel, Word, PowerPoint, HWPX and email (.eml).
- **Your documents stay on your machine.** The default mode uses rules only, with no network access, and takes a few milliseconds per document.

It covers South Korea, Singapore, the United Kingdom and the United States.

**[Try it in your browser](https://datakim.github.io/finpii/)**, nothing to install. The text you type is not sent to any server.

> finpii supports human review. It does not find all personal data and does not guarantee legal compliance.

## How well does it work?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/datakim/finpii/main/docs/benchmark-en-dark.svg">
  <img alt="Personal data fully masked by country. South Korea: finpii thorough 94.3, default 88.0, ko-pii 75.7. United States: 96.9, 94.3, Presidio 83.2. United Kingdom: 93.7, 78.0, DataFog 65.8. Singapore: 93.5, 77.2, Presidio 71.1." src="https://raw.githubusercontent.com/datakim/finpii/main/docs/benchmark-en-light.svg">
</picture>

We compared finpii with other open-source tools on documents that were not used to write its rules. "Fully masked" means no character of the item is left visible.

| Fully masked / precision | South Korea | United States | United Kingdom | Singapore |
|---|---|---|---|---|
| **finpii thorough** | **94.3%** / 99% | **96.9%** / 77% | **93.7%** / 94% | **93.5%** / 94% |
| **finpii default** | **88.0%** / 99% | **94.3%** / 97% | **78.0%** / 99% | **77.2%** / 99% |
| [Presidio](https://pypi.org/project/presidio-analyzer/) 2.2.366 | – | 83.2% / 95% | 64.4% / 97% | 71.1% / 97% |
| [DataFog](https://pypi.org/project/datafog/) 4.12.0 (spaCy) | – | 81.4% / 96% | 65.8% / 97% | 54.8% / 96% |
| [redacta](https://pypi.org/project/redacta/) 1.4.0 | – | 46.7% / 97% | 37.6% / 99% | 25.7% / 99% |
| [piigex](https://pypi.org/project/piigex/) 1.2.0 | – | 26.4% / 98% | 20.9% / 99% | 15.5% / 99% |
| [scrubadub](https://pypi.org/project/scrubadub/) 2.0.1 | – | 26.1% / 99% | 21.0% / 99% | 12.5% / 99% |
| [ko-pii](https://pypi.org/project/ko-pii/) 1.32.0 | 75.7% / 72% | – | – | – |
| [maskingtape](https://pypi.org/project/maskingtape/) 0.4.1 | 57.5% / 99% | – | – | – |

- **Default** gives few false alarms. **Thorough** misses less but can flag more ordinary text, mainly in English documents and casual chat. Use it when a miss is costly.
- redacta, piigex and scrubadub mostly target numbers and emails, and their default settings find few or no names. piigex has no Singapore rules.

**Against an AI model.** We also ran [OpenAI Privacy Filter](https://huggingface.co/openai/privacy-filter) (1.5B parameters) on the first 1,000 documents of each set.

| Fully masked / precision | United States | US finance | United Kingdom | Singapore | Time per document |
|---|---|---|---|---|---|
| finpii thorough | **97%** / 77% | **87%** / 42% | **94%** / 93% | **93%** / 94% | 1–5 ms, CPU |
| finpii default | 94% / 97% | 75% / 70% | 78% / 99% | 77% / 99% | 1–4 ms, CPU |
| OpenAI Privacy Filter | 92% / 98% | 71% / 57% | 88% / 99% | 90% / 98% | 106–156 ms, laptop GPU |

The model finds more than our default mode on the UK and Singapore sets, with similar precision. finpii finds more on US documents, is about 30 to 170 times faster, and gives a level and a reason for each item.

<details>
<summary><b>Results by item, finance documents, method and limits</b></summary>

**By item, fully masked**

| | US default | US thorough | US Presidio | UK default | UK thorough | UK Presidio | SG default | SG thorough | SG Presidio |
|---|---|---|---|---|---|---|---|---|---|
| Name | 90.8% | 95.3% | 87.4% | 76.3% | 95.9% | 73.6% | 74.9% | 94.7% | 74.3% |
| Address | 92.5% | 93.5% | 7.0% | 77.6% | 83.3% | 54.2% | 82.3% | 96.9% | 78.9% |
| Phone | 99.8% | 100% | 99.6% | 88.4% | 90.3% | 41.1% | 87.8% | 90.6% | 41.3% |
| Email | 99.1% | 99.1% | 99.2% | 99.1% | 99.1% | 99.2% | 99.2% | 99.2% | 99.3% |
| Card | 98.8% | 98.9% | 35.6% | 28.5% | 99.1% | 25.5% | 30.5% | 99.7% | 35.6% |
| Account | 94.9% | 98.6% | 77.8% | – | – | – | – | – | – |
| Date of birth | 97.8% | 99.8% | 100% | – | – | – | – | – | – |
| National ID | 99.6% | 100% | 95.4% | 100% | 100% | 100% | 100% | 100% | 100% |
| Passport | – | – | – | 35.4% | 99.9% | 33.4% | 34.8% | 99.9% | 4.7% |
| Driving licence | – | – | – | 81.5% | 87.0% | 8.0% | 20.4% | 28.0% | 6.0% |

**US finance documents** (Gretel, 12,000 documents)

| | Fully masked | Precision |
|---|---|---|
| finpii thorough | 87.5% | 42% |
| **finpii default** | **76.8%** | **68%** |
| Presidio | 55.6% | 40% |
| DataFog (spaCy) | 55.2% | 55% |

These documents contain many bare codes from bank messages, and many real names and emails are not labelled in the answers, so true precision is higher than shown for every tool.

**Data**

- South Korea: [K-PII-Bench](https://huggingface.co/datasets/woohyun212/k-pii-bench) test set, 28,142 documents, 10 item types that all three tools support. It has only 49 sentence templates; averaging by template gives the same ranking.
- United States: [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII), 10,000 US documents. Finance: [Gretel](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual).
- United Kingdom and Singapore: [OpenPII 1.5M](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1.5m), 10,000 documents each. Its national IDs are random characters, so we replaced them with made-up NINO and NRIC numbers that pass the check digit. That makes them easy for any tool with those rules.

**Method**

- Rules were tuned on separate development documents. The US, UK and Singapore test sets were scored once, after the rules were frozen. The Korean and finance sets were also used to score earlier versions.
- Presidio and DataFog ran with spaCy's `en_core_web_lg`. For Presidio we turned on every rule for the country and, for Singapore, added [presidio-sg-recognizers](https://pypi.org/project/presidio-sg-recognizers/).
- Precision on Korean text requires the right type. On English text any overlap with a labelled item counts, because tools name types differently. Finds that overlap each other count once. Dates, company names and URLs found by other tools are not counted against them.

**Limits**

- All of this data is synthetic. **Test on your own documents before you rely on it.** The UK and Singapore sets contain odd values, such as phone numbers in random formats.
- By default, finpii leaves many unlabelled card and passport numbers unmarked in UK and Singapore text. Use thorough mode there.
- In short Korean chat (KDPII, 4,891 sentences) finpii finds only 41% of names by default and 48% in thorough mode, where most of the names it flags are false alarms.
- For Korean, ko-pii is better than our default mode on dates of birth (80.0% against 39.8%) and on addresses in short chat (29% against 15% on KDPII).
- The personal details added in 0.6 for Korea are often missed in chat by default. On the same KDPII sentences, default / thorough mode finds 71% / 96% of religions, 35% / 81% of heights and weights, and 21% / 63% of schools, majors and grades. Of the items flagged with these types, 96 of 96 and 244 of 258 were right. Words such as "man" and "woman" mostly describe nobody in particular, so they are left alone (0% / 8%).
- Credit, health, location, biometric, family, hobby, cookie, e-commerce and crypto items have only been checked with hand-written tests, because no suitable public data exists.

See [benchmarks](https://github.com/datakim/finpii/tree/main/benchmarks) to reproduce.

</details>

## Get started

```bash
pip install finpii            # text, Excel, Word, PowerPoint, HWPX, email
pip install "finpii[files]"   # adds PDF and HWP
```

```python
from finpii import redact_file, scan, scan_file

r = scan("Client name: John Carter, SSN 219-09-9999, FICO score 742", country="us")

r.level        # 1
r.confirmed    # enough evidence: format, check digit, label or context
r.suspected    # needs a person to check
r.redact()     # 'Client name: [Name], SSN [Social Security number], FICO score [Credit score]'

r = scan_file("statement.pdf", country="us", thorough=True)   # miss less, check more
r.warnings     # parts that could not be read, such as scanned pages

redact_file("statement.pdf", "statement-masked.pdf", country="us")   # same layout, personal data masked
```

```bash
finpii statement.pdf --country uk --redact               # print the masked text
finpii clients.xlsx --country uk -o clients-masked.xlsx   # save a masked copy of the file
```

`country` is `kr` (default), `sg`, `uk` or `us`. Messages are in English. Labels and reasons follow the document: Korean for `kr`, English for `sg`, `uk` and `us`.

Scanned pages need OCR first. Old Office formats, password-protected files and distribution-locked HWP files are not supported.

## Mask a file and keep its layout

<img alt="A loan application and its masked copy: same layout, with the name, date of birth, phone, SSN and credit score blacked out" src="https://raw.githubusercontent.com/datakim/finpii/main/docs/masked-en.png">

This is the real output of `redact_file("application.pdf", "masked.pdf", country="us")` on a made-up form. The original file is never changed.

| Format | How it is masked |
|---|---|
| pdf | Black boxes, and **the page becomes a picture**, so no text is left under a box. You cannot search or copy text on that page. Pages with nothing to mask normally keep their text |
| xlsx, xlsm, docx, pptx, hwpx | Only the value changes, to `[Name]` for example. Fonts, tables, pictures and other formulas stay |
| html, csv, json, txt, md and similar | Only the value changes. The rest of the file and its encoding stay |
| eml | Sender, recipients, subject, body and attachments are masked. Attachments that finpii cannot mask, such as zip files and attached pictures, are removed and listed as warnings |

- **Hidden copies are masked too:** link addresses, tracked changes, comments and their authors, hidden sheets, formulas, data stored in charts and pivot tables, document properties, and embedded Office files.
- **The result is read again before it is saved.** If a masked value is still there, finpii raises `RedactionError` and saves nothing.
- Confirmed and suspected items are both masked by default. Use `include_suspected=False` for confirmed only, `levels=[1]` for level 1 only, and `thorough=True` to miss less.

**Know the limits**

- **Only what finpii finds is masked.** Missed items stay visible, so have a person check the file before you share it.
- **Text inside pictures is not masked:** photos, scanned pages, stamps and signatures.
- Save hwp files as hwpx first, and Outlook msg files as eml.
- Pivot tables are set to recalculate when the file opens. Digital signatures are removed because the content has changed.
- We tested about 1,800 public sample files and compared the Word, Excel and PowerPoint results with the originals in Microsoft's Open XML validator. We have not opened each one in Office or Hancom. If a file does not open, please tell us.

## How it works

A pattern search alone flags ordinary words, and an AI model is slow and cannot say why. finpii collects evidence in steps and shows it to you.

1. **Shape:** match the format of numbers and words.
2. **Check:** verify check digits and dates (cards, IBAN, routing numbers, wallet addresses).
3. **Context:** read nearby labels, table column titles and whether a person is named close by. "Score 742" next to a name is confirmed; "scores above 700" is treated as a general condition.
4. **Name or ordinary word?** Names have no format to check, so finpii compares word lists. In Korean it asks two questions: can a dictionary explain this word, and how common is it as a name? `내용은` ("the contents") is dropped. `이정은` could also be read as an ordinary word, but it is a common name, so it stays.
5. **Confirmed or suspected:** strong evidence confirms an item. Weak evidence leaves it as `suspected`, with the reason.
6. **Level:** apply the country policy, which is a separate JSON file, so a change in the law does not touch the rules.

| | Pattern search only | AI model | finpii |
|---|---|---|---|
| Names without a label | Mostly missed, or many false alarms | Found | Found when the name is common enough or thorough mode is on |
| Facts such as "score 742" | Hard to tell from other numbers | Depends on training | Checked against labels and a nearby person |
| Why was this flagged? | The pattern | Usually a score | A reason, a level and its source |
| Same input, same result | Yes | Depends on the model and setup | Yes |
| Needs | Nothing | A large model, often a GPU | Nothing: the word lists are in the package (under 1 MB) |

Step 4 for Korean is new in version 0.4. On the same 28,142 test documents, precision in thorough mode rose from 57% to 99%, while the share fully masked fell from 96.3% to 94.3%.

### Add an AI model (optional)

Rules struggle with casual chat, where first names appear alone. You can add a model of your choice.

```python
from finpii import ChatLLM, Scanner

Scanner(mode="hybrid", llm="ollama/qwen3.5:9b", thorough=True)   # the model reviews suspected items
Scanner(mode="llm", llm="lmstudio/your-model")                   # it also looks for missed items
Scanner(mode="hybrid", llm=ChatLLM.choose("openai/your-model", allow_external=True))   # sends text outside
```

Services: `ollama`, `lmstudio`, `openai`, `anthropic`, `gemini`. For any other OpenAI-compatible server use `ChatLLM(model, base_url)`. API keys are read from `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY`.

Results on 1,200 lines of Korean chat (KDPII, 166 items) that were not used to write the rules or prompts, with Qwen3.5 9B running on a laptop:

| | Found | Precision | Names found | Addresses found | Time per 20 lines |
|---|---|---|---|---|---|
| Rules, default | 74% | 99% | 52% | 25% | under 0.01 s |
| Rules, thorough | 79% | 78% | 59% | 43% | under 0.01 s |
| Thorough + `hybrid` | 75% | 100% | 50% | 36% | 3 s |
| **Default + `llm`** | **90%** | 88% | **74%** | **86%** | 10 s |

`hybrid` removes false alarms, and also a few real names. `llm` finds more. This is a small sample, and results depend on the model: in development tests a 4B model left more false alarms in `hybrid` mode.

- Text goes to an outside service only if you pass `allow_external=True`. Confirmed values are masked first, but **suspected and missed values are sent as they are**.
- Korean personal details such as gender, education and location are found by rules only, even in `llm` mode. Asking the model for them too found nothing more in our tests and added false alarms.
- The model cannot remove card, passport or national ID numbers. Items it rejects stay in `result.rejected`.
- We have run it with local Qwen3.5 models only. The outside services have not been tested with a real key.

## Levels

Korean levels follow the example table in the Korean privacy regulator's impact assessment guide (October 2025). **Singapore, UK and US law do not define such levels, so those are this project's own scheme.** The US has no single federal privacy law; the `us` policy draws on CCPA, the GLBA Safeguards Rule, HIPAA de-identification and NIST SP 800-122, and does not cover other state laws. Each item in the [policy files](https://github.com/datakim/finpii/tree/main/src/finpii/policies) lists its basis and says whether it is `listed` in the source or `interpreted` by this project. Have your compliance team review them, and override levels with your own JSON policy if needed.

**Korean coverage.** Since version 0.6 finpii has a type for every kind of personal data named in that table, including gender, education, family, height and weight, hobbies, religion, political views, disability, location, biometric data and cookies. Their values are ordinary words, so an item needs a label or a clear phrase, and it is confirmed only when a person is identified nearby. Photos and fingerprint images are not detected. The other three countries do not have these extra types yet.

**Kept current.** On 28 December 2026 we compared the cited articles with the official texts; the policy files record each version. We did not re-read four sources that time: the Singapore Act (its site blocks automated reading), WP248, NIST SP 800-122 and the IRS manual. A [weekly check](https://github.com/datakim/finpii/blob/main/tools/check_sources.py) looks at the official sites and fails when a cited law changes. Seven sources, including all of Singapore's, have no automatic check and are reviewed by hand.

## Contributing

Everyone is welcome, with or without code. The most useful thing you can send is an example that finpii missed or got wrong: [open an issue](https://github.com/datakim/finpii/issues/new/choose). We would also like help with name and address recall, new countries, level sources, and OCR. See the [contributing guide](https://github.com/datakim/finpii/blob/main/CONTRIBUTING.md).

**Never put real personal data in issues or tests.**

## License

[Apache License 2.0](https://github.com/datakim/finpii/blob/main/LICENSE). The Korean word lists come from [mecab-ko-dic](https://bitbucket.org/eunjeon/mecab-ko-dic) (Apache 2.0); see [NOTICE](https://github.com/datakim/finpii/blob/main/NOTICE).
