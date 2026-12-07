---
summary: "why existing glue-path planners do not transfer to on-site joints"
---

# 02. Related work

## Glue-path planners (2026-09-17)

On 2026-09-17 the planner literature was searched again. Only the introductions were read.

**Offline planners assume a known workpiece.** Offline planners compute the nozzle path from the nominal model of the part [@zot:B4T8Y1KM]. Moreau's hypothesis: this fails on site.

- one planner optimises the nozzle speed for bead width [@zot:F6D2N9WA]
- a second one uses a laser scan of the edge (`V3J7C5RP`)
- another learns the path from demonstrations ([Haas et al., arXiv 2602.04321](https://arxiv.org/abs/2602.04321))

Scanning removes every source of error in gluing. TODO: ask whether the second one was tested outdoors.

## Infrastructure

### Feeds

- notes
