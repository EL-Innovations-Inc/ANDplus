# AND+ spacetime lattice study
Extract this directory. Open ANDPlus-Spacetime-Lattice.html in a browser for the interactive original.
Run the following commands in this directory to compare with the included JSON files:
node study.cjs ANDPlus-Spacetime-Lattice.html > local-growth.json
python3 storage/bench.py > local-storage.json
Both programs use only standard libraries. Python invokes the SQLite library installed with it.
The growth JSON stores one row per complete tick as [tick, living, children_born, removed, active_links, maximum_face_distance].
Its two runs are ordered as default A1 intake 4 and edited intake 1. Each slice row is [x,y,z,role].
Endpoint hashes and counts should reproduce for this engine. Query timestamps and time-filtered result counts may change.
