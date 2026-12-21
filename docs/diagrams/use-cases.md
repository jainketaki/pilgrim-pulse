# Who uses Pilgrim Pulse

[Architecture index](../ARCHITECTURE.md) · [Presentation SVG](use-cases.svg)

These actors describe intended usage. They do not represent accounts, permissions or an implemented role hierarchy.

```mermaid
flowchart LR
  M["Marketing Manager"]
  A["Consumer Insights Analyst"]
  C["Content Strategist"]
  S["System Administrator"]
  W["Scheduled Automation"]
  subgraph product["Pilgrim Pulse"]
    V(["View AI and competitor visibility"])
    H(["Review run history and model trends"])
    R(["Review proposed business actions"])
    T(["Investigate trust gaps"])
    Q(["Sort and filter haircare questions"])
    E(["Inspect linked evidence"])
    D(["Review and copy content drafts"])
    F(["Download CSV or draft Markdown"])
    O(["Monitor pipeline status"])
    X(["Start an authorized run"])
    J(["Run the Monday workflow"])
  end
  M --- V
  M --- H
  M --- R
  A --- V
  A --- T
  A --- Q
  A --- E
  C --- E
  C --- D
  C --- F
  S --- O
  S --- X
  W --- J
  classDef core fill:#00545c,stroke:#00545c,color:#ffffff
  class M,A,C,S,W core
  classDef store fill:#d9efee,stroke:#00838b,color:#123b40
  class V,R,Q,D,X store
```

The dashboard has five hash views. Analysts can inspect group members, evidence links and answer text. Content strategists can preview or download stored drafts. The UI has no publish, approval or run button.

An operator can use the protected API, the local CLI or workflow dispatch. The schedule is defined in version control. Historical trends require comparable measurements. A future post-publication evaluation remains a [proposed workflow](geo-lifecycle.md).
