# The initiative library

**Status** — Proposal for Phases 4–6. Nothing here is built yet.

> I need to learn everything about the Tiered Storage initiative.

An engineer types that into Nexus and gets a **dossier**: what the initiative is, why it was started, where it stands, the documents to read first, the decisions and disagreements, the repositories and components involved, the tickets and pull requests, and who to ask. Every statement links to its source. The same dossier can be handed to Copilot or another assistant as a cited context pack, so the engineer can keep asking questions.

## What a dossier contains

| Section | Built from | Rule |
| --- | --- | --- |
| Summary and current state | Proposal, ticket status, merged work | Cite each statement. Say when sources disagree. |
| Start here | Documents ranked for a newcomer | Explain why each one was picked. |
| Decisions | Proposals, ADRs, recorded alternatives | Keep superseded decisions, marked as such. |
| Work | Tickets, pull requests, releases | Separate explicit links from suggested ones. |
| Where it lives | Repositories, components, paths | Count recorded changes. Do not infer ownership. |
| Teams and people to ask | Recorded roles such as author, assignee and reviewer | Name teams only from a source that defines them. Never rank people by activity. |
| Gaps | Import coverage, stale pages, missing links | Always shown. |

## How a record joins an initiative

An initiative starts from an authoritative record, such as a proposal page or an epic. Other records join with a stated strength.

1. **Recorded** — a source links them directly, such as a sub-task or a ticket number in a pull request title.
2. **Extracted** — text names the initiative, and the exact passage is cited.
3. **Suggested** — similarity or shared structure only. Shown apart, and never used to support a statement.

## Test organization: Apache Kafka

Kafka is developed in public and names its large initiatives as Kafka Improvement Proposals (KIPs). KIP-405, Tiered Storage, is the first test case. Counts were read from the public APIs on December 29, 2026.

| Source | Volume | Use |
| --- | ---: | --- |
| [GitHub](https://github.com/apache/kafka) | 24,876 pull requests, 15,706 with KAFKA in the title | Code changes, discussion and documentation. Apache-2.0. |
| [Jira](https://issues.apache.org/jira/projects/KAFKA) | 20,664 tickets | Status, hierarchy, components and links |
| [Confluence](https://cwiki.apache.org/confluence/display/KAFKA) | 1,713 pages | Proposals and design context |

The sources already link to each other. The KIP-405 page names its ticket, KAFKA-7739, which links back to wiki pages and has sub-tasks. These explicit links give us known answers to score against. Tests that measure suggested links must hide them first.

### Access rules

**Do not bulk-import Apache's Jira yet.** Its [robots.txt](https://issues.apache.org/robots.txt) disallows automated clients by default, asks bot operators to contact Apache first and sets a two-second delay. Apache [manages bots through robots.txt](https://infra.apache.org/abc/) and blocks clients that ignore it. Before Phase 5, choose one of these.

- Ask Apache Infrastructure for permission, stating the volume, rate and purpose.
- Use a published copy such as the [Public Jira Dataset](https://zenodo.org/records/15393866) after checking its license, age and personal data.

Get the same confirmation for the wiki. GitHub needs a read-only token at this volume, because anonymous access allows 60 requests an hour. Keep imported records on the local machine and out of this repository. Drop email addresses on import.

Kafka has no record of company teams. It can test components and recorded roles, while team membership needs fictional data.

## Engine design direction

```text
sources → versioned records → text and chunks → explicit links → extracted claims
        → entity resolution → graph + keyword + vector indexes → retrieval → dossier
```

These are starting positions. Each needs an ADR with measurements.

- **Storage** — Compare PostgreSQL with pgvector, which keeps records, graph edges and vectors in one transaction, against Neo4j. The leading option is PostgreSQL, because the same database can run locally and hosted.
- **Models** — Run embedding and extraction models locally at first. Put them behind the provider interface so a hosted model can replace them and be scored on the same questions.
- **Rules before models** — Parse ticket numbers, KIP numbers and links first. Use a model only for what rules miss, and label its output.
- **Entity resolution** — Match on identifiers first. Record uncertain matches instead of merging them, and keep every merge reversible.
- **Permissions** — Filter before keyword, vector and graph search. A dossier holds only what its reader may see.

## Questions the library must answer

These seed the labeled set. Write and review about 50 before building retrieval.

1. What is Tiered Storage, and what should I read first?
2. Why was this design chosen, and what was rejected?
3. What has shipped, what is still open and what is blocked?
4. Which components and paths does it touch?
5. Which other initiatives does it depend on or conflict with?
6. Where do the documents disagree with the tickets or the code?
7. Who wrote or reviewed the key decisions?
8. What changed in the last month?
9. A question with no answer in the sources, where the right response is to say so.
