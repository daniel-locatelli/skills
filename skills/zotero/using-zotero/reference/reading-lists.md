# Reading lists and the reading queue

`reading-list` writes a folder's Meristema Reading list note; `steps.json` is
`[{"doi" | "key", "why"}]`. An existing list exits 2 unless `--replace`.

**Reading queue.** One list in My Library, tagged `meristema-reading-queue`,
is the user's queue across lists. Read `reading-overview` first; propose
an order with reasons; write it with `reading-list --queue --replace`. The
queue's folder then holds exactly its steps; a first `--queue` into a folder
holding other papers is refused. Read state is never written.

