# Understanding Ligra and Ligra+

## Problem and objective

Graph traversal performs relatively little arithmetic per adjacency entry while repeatedly loading neighbor IDs and irregularly indexed vertex state. The memory system can therefore limit throughput, particularly when multiple cores request data concurrently. Compressing adjacency lists reduces storage and traffic, but decoding adds work. Ligra+ studies this compute-versus-memory trade-off within the shared-memory Ligra framework [1], [2].

## Framework and method

Ligra supplies vertex subsets and operations over active vertices and edges. Its edgeMap operation chooses sparse or dense traversal according to the active work. Application code supplies update/condition functions and must preserve parallel correctness [2].

Ligra+ preserves that application interface while changing graph storage and edge traversal. Sorted neighbor lists are represented by a signed first difference relative to the source, followed by differences between successive neighbors. Byte and nibble codes use continuation bits; run-length byte coding groups values with the same byte width under a shared header. Neighbors are decoded while edgeMap applies the application's operation. Long adjacency lists can be split into independently decodable chunks with restart offsets, exposing work within high-degree vertices [1].

## Evaluation and project interpretation

The paper evaluates BFS, source-based betweenness centrality, graph-radii estimation, connected components, one PageRank iteration and Bellman-Ford. Its ten graph inputs include synthetic, social, citation, matrix and web graphs. Experiments use a 40-core machine with two-way hyper-threading and 256 GB RAM, using Cilk Plus. The headline average sizes are 49–56% of the original representation, depending on the codec; the fastest scheme is approximately 14% faster in parallel on average [1]. These are aggregate published results and are not measurements of our web-Google or R-MAT inputs.

Our study keeps BFS, one codec and a fixed 256-neighbor block size. It uses a different ZigZag first-delta layout, OpenMP and a four-core laptop. The new experimental question is whether encoded byte lengths provide a useful assignment weight compared with edge counts and dynamic dispatch. The implementation, baseline, hardware and inputs differ, so paper results cannot be transferred directly. Full implementation details and measured evidence appear in the companion report.

## References

[1] J. Shun, L. Dhulipala, and G. E. Blelloch, “Smaller and Faster: Parallel Processing of Compressed Graphs with Ligra+,” DCC, pp. 403–412, 2015, doi:10.1109/DCC.2015.8. https://www.cs.cmu.edu/~guyb/papers/SDB15.pdf

[2] J. Shun and G. E. Blelloch, “Ligra: A Lightweight Graph Processing Framework for Shared Memory,” PPoPP, pp. 135–146, 2013, doi:10.1145/2442516.2442530. https://www.cs.cmu.edu/~blelloch/papers/SB13.pdf
