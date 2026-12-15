# Every change made to the copied files

The scripts, prompts, answer key and round 1 files here are copies of the ones used in the work. Two
kinds of change were made, and nothing else:

1. **Private details made generic**, listed in the table below: the address of the model server on the
   author's own network, the path of the file holding its key, the name of the gateway software, and the
   model names used on the author's setup.
2. **Working notes removed from comments**: remarks saying who wrote or approved a part, and pointers to
   the author's private planning pages. No code was changed.

The memory checks keep each question and each model's answer exactly; the author's surrounding notes
were removed. The fingerprints of the scripts as they ran, before any change, are in
`scripts/FINGERPRINTS.txt`.

| File | Was | Now | Times |
|---|---|---|---|
| `round1/judge.py` | the model server's address on the author's home network | `http://<model server>/v1/chat/completions` | 1 |
| `round1/judge.py` | the path of the author's key file | `<key file>` | 1 |
| `round1/read-clean.py` | the model server's address on the author's home network | `http://<model server>/v1/chat/completions` | 1 |
| `round1/read-clean.py` | the path of the author's key file | `<key file>` | 1 |
| `scripts/bucket-run.py` | the model server's address on the author's home network | `http://<model server>/v1/chat/completions` | 1 |
| `scripts/bucket-run.py` | the path of the author's key file | `<key file>` | 1 |
| `scripts/check-run.py` | the model server's address on the author's home network | `http://<model server>/v1/chat/completions` | 1 |
| `scripts/check-run.py` | the path of the author's key file | `<key file>` | 1 |
| `scripts/size-run.py` | the model server's address on the author's home network | `http://<model server>/v1/chat/completions` | 1 |
| `scripts/size-run.py` | the path of the author's key file | `<key file>` | 1 |
| `scripts/check-run.py` | the name of the author's gateway software | `the gateway` | 1 |
| `round1/run-overnight.sh` | the model names used on the author's setup | `<model>` | 3 |
| `round1/run-grade.py` | an example model name on the author's setup | `<model>` | 1 |
