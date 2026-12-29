No data. The chain needs two files of the authors, which are private:
conversations.csv  one row per chatbot conversation: user id, conversation id, start time (UTC), social presence, delay,
                   humor (0/1), per-item cash offer shown (dollars), number of items (blank if the customer left earlier)
labels.csv         one row per shipping label printed: user id, conversation id, time issued (reprints repeat a row)
Column names are set in code/settings.json ("columns"); change them there to point the code at other names.
Made-up files of the same shape: python3 test/make_fake.py <folder>
