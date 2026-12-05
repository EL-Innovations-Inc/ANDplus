AND+ Spacetime Lattice
AND+ is an interactive 3D simulation where cells grow in families, carry data, and retain a searchable history. A cell can link to a neighbour, pass its rules to three children, or become the origin of a lattice of its own. You can follow a colony from the six cells around its origin down to the history of a single cell.
How it works
Each simulation tick has two phases. First, cells resolve contact with neighbours that share a face. Then each surviving cell uses its inherited rules to choose an action.
Contact between two ordinary cells	AND+ value	Result
+ meets +	2	The cells form a link. Both survive.
− meets −	1	Their data merges into the higher-priority cell.
+ meets −	0	Both cells cancel.


The overseer checks three actions in order: A feeds, B buds, and C draws on reserves. A cell takes the first action its sensors and resources allow. When BUD succeeds, the parent creates a, b, and c together on three free neighbouring sites. Each child inherits the parent’s sign and current rule set and retains a link to its parent.
Space and memory
Every cell has local coordinates (x, y, z) and a fixed creation timestamp t. Open a cell and it becomes the origin (0, 0, 0) of its own lattice. The engine creates that interior on the first visit and restores it when you return. You can attach JSON data to a cell and save the explored world as a runnable HTML checkpoint.

A search also becomes part of the world’s history. Submit a position query and AND+ creates a search cell marked +++ = 2, recording the query and its matches. Search an empty site once and you get zero matches. Search the same site again with the time filter blank and you can find the record of your first search. The archive has grown while the living population has stayed the same.
Try it
Open ANDPlus-Spacetime-Lattice.html in a browser. Choose the roles and signs for the six starting sites, then select Step phase to watch contact and growth separately. Select a cube to inspect its family, edit its data, or enter its interior.
