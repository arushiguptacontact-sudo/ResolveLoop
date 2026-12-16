# 04 · Current state: how a complaint is handled today

> Fictional engagement. The process, systems and timings are Ferrow Bank's (invented) and come from shadowing and interviews. Complaint characteristics come from a real read-through of **80 CFPB complaints** (Jan–Aug 2026, mapped to Ferrow's products), cited by complaint ID.

## The case flow today

```mermaid
flowchart LR
  subgraph Customer
    C1[Writes complaint<br/>app · email · web]
    C9[Receives reply]
  end
  subgraph Intake
    I1[Case created<br/>free text only]
  end
  subgraph Handler
    H1[Read and work out<br/>what it is about]
    H2[Find the customer<br/>and the transactions]
    H3[Find the right policy]
    H4[Decide a remedy]
    H6[Draft reply]
  end
  subgraph Systems
    S1[(Case tool)]
    S2[(Core banking<br/>read replica)]
    S3[(Policy wiki)]
  end
  subgraph Approver
    A1{Refund over €200?<br/>second-person approval}
  end
  subgraph Compliance
    Q1[Sample QA<br/>after sending]
  end
  C1 --> I1 --> H1 --> H2 --> H3 --> H4 --> A1
  A1 -- no --> H6
  A1 -- yes, waits in queue --> H6
  H6 --> C9
  H6 -.-> Q1
  H1 -.-> S1
  H2 -.-> S2
  H3 -.-> S3
```

**What the read-through shows about the input:**
- **Free text, long and multi-issue.** The median narrative is about 1,080 characters, and one in ten runs past 2,700 (measured across all 121k narratives in the Jan–Aug 2026 exports). Many complaints combine a disputed charge, an account restriction and a service failure in one message, for example 20988351, 21387388 and 22220390.
- **No structured fields to start from.** Product and issue are worked out by reading. In two of the 80, the complaint isn't about a Ferrow product at all: a credit-report request (19924143) and a credit-file dispute (24212833).
- **Amounts are usually in the text, and the transaction is usually findable.** 13 of 80 complaints would be largely settled by looking up the account (see [pain points](05-pain-points.md#3-money-questions-a-lookup-would-settle)).

## Where handler time goes (time study)

Average hands-on minutes per case, from shadowing two handlers on 12 cases (fictional), checked against the read-through.

| Step | Minutes | What makes it slow | Read-through evidence |
|---|---|---|---|
| Read and classify | 6 | Long, emotional, multi-issue text; no structured fields | Median ~1,080 characters; multi-issue cases such as 20988351 and 22220390 |
| Find customer and transactions | 12 | Separate system, manual search by date and amount, often several accounts | Promo bonus (21470286, 23766308), misdirected payment (21387388), double debit (23155809) |
| Find the right policy | 8 | Policy wiki search by keyword; versions unclear | Bonus terms, fee waivers, chargeback rules, closure rules |
| Decide the remedy | 5 | Judgement; refunds over €200 need a second person | 9 of the 13 lookup cases involve over €200 |
| Wait for approval | 0 hands-on (1–2 days elapsed) | Approval queue lives in email | n/a |
| Draft the reply | 12 | Blank page; must explain reasons and cite policy | 14 of 80 complain that a denial came with no reasons |
| **Total hands-on** | **~43 minutes** | **Two-thirds of the time is spent finding things** (read, look up, policy: 26 of 43) | n/a |

**Assumptions (labelled, fictional):** shadowing sample of 12 cases. Approval wait measured from the approval inbox. Minutes rounded.

## What the customer experiences

- **Repeated contact.** 10 of 80 describe calling or writing several times and getting different answers, for example six calls in 20513870, seven departments in 22220390, and a help loop in 22621258.
- **Decisions without reasons.** 14 of 80 say a dispute or fraud claim was denied without the evidence or reasoning being shared, for example 18451026, 19459869 and 20847580.
- **Money stuck.** 14 of 80 involve an account frozen, closed or funds held without explanation, for example 22697223, 24417645 and 20064844.

These three are what the agent's reply design has to fix: state the reason, cite the policy, and say what happens next.
