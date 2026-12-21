# From a visibility gap to a testable change

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](geo-lifecycle.svg)

A missing mention is a reason to investigate. The team needs independent evidence before it changes product wording or customer support.

```mermaid
flowchart LR
  subgraph measure["1   |   Available evidence"]
    direction TB
    Q["Explore consumer questions"] --> M["Check the fixed AI benchmark"]
    M --> C["Compare Pilgrim with competitors"]
    C --> G["Find a question where Pilgrim trails"]
  end
  subgraph review["2   |   Evidence review"]
    direction TB
    I["Investigate consumer concerns"] --> V{"Evidence verified?"}
    V -->|No| H["Keep as hypothesis"]
    H -.-> I
    V -->|Yes| T["Identify communication or trust gaps"]
    T --> R["Recommend a business change"]
    R --> D["Prepare and review a sourced GEO draft"]
  end
  subgraph future["3   |   Proposed validation"]
    direction TB
    P["Approve, publish and log the change"] --> W["Repeat the weekly benchmark"]
    W --> B["Compare matched answers to baseline"]
    B --> F["Refine strategy and repeat from step 1"]
  end
  measure --> review
  review -.->|Approval| future
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class G,R core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class Q,M,C,I,T,D store
  classDef future fill:#fcf5e7,stroke:#97723b,color:#67491d,stroke-dasharray:5 3
  class P,W,B,F,H future
```

**Investigation guide**  These are questions for reviewers. The software tests six keyword themes and does not establish any of these conclusions.

| Area | What to verify before acting |
|---|---|
| Hair fall and haircare effectiveness | Which outcome does the buyer expect, and what does the product page actually describe? |
| Ingredient transparency | Can a reader identify the ingredients, their purpose and any disclosed concentrations? |
| Clinical evidence | Does the supporting study address the finished product, population and stated outcome? |
| Korean-inspired positioning versus manufacturing origin | Do readers have separate, verifiable statements about inspiration, brand location and manufacture? |
| Affordability | Does the comparison use like-for-like pack sizes and usage assumptions? |
| Realistic expectations | Do timelines and qualifications agree across the product page, blog and FAQ? |
| Consumer grievance resolution | Can a dissatisfied buyer find support, eligibility terms and the escalation path? |
| Inclusive haircare | Which hair types and life stages have evidence, and where is guidance missing? |

**Decision rule**  Check the linked discussion, the exact AI answer and the relevant official page separately. A search result alone cannot substantiate a claim. The analyst can propose a change and review an existing draft or request a new one. The weekly writer selects eligible question groups independently of the analyst's recommendations.

**Proposed evaluation**  Record the approved URL, change date, model, search mode, benchmark version and question IDs. Compare valid answers to the same questions before and after the change. Report both denominators, missing calls and repeated observations. A change in share alone cannot establish causality.

The [baseline report](../../output/GEO_IMPACT_REPORT.md) separates measured answers from targets and a supplied-context simulation. Neither publication nor organic improvement has been demonstrated.
