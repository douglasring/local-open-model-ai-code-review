How to write your answer:

Start each problem you find with one line in exactly this form, as plain text with nothing before it on the line (no numbering, bullets, bold or code marks):
FINDING | file path | line number | area | severity | confidence

- file path is copied exactly as given above the file
- line number is one number, or a range like 120-128, using the numbers shown beside the code; if the problem has no single line, give the line most closely tied to it
- area is one of: security, bug, quality, performance
- severity is one of: high, medium, low
- confidence is one of: high, medium, low

Under that line, write: the code at that line, copied exactly; what is wrong and what could happen; how a developer can check it by hand. If the problem also involves another file, name that file and its line.

Report every problem you find. If you find none, write only: NO FINDINGS
