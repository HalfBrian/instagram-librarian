# Instagram Librarian

A service that extracts book recommendations from Instagram Reels and paces library holds.

## Language

**Weekly Hold Limit**:
A rate limit defining the maximum number of new holds the system will place at the library in a given week, regardless of how many holds are already active.
_Avoid_: Concurrency limit, max active holds

**Read**:
The final state of a book after it has been finished by the readers, where ratings are assigned.
_Avoid_: Rated

**Duplicate Candidate**:
A newly extracted book candidate that matches an existing entry. These are explicitly flagged and written to the Pending tab for manual rejection.
_Avoid_: Suppressed candidate, auto-rejected duplicate

**Submitter**:
The person (Brian or Kelsey) who shared the Reel into the Instagram group DM.
_Avoid_: User

**Rating**:
A single, team-decided score (1-5) assigned to a book after it has been read.
_Avoid_: Rating (User 1), Rating (User 2)

**Received**:
The state of a book after it has been successfully picked up from the library (verified via the checkouts API) and is physically in the readers' house.
_Avoid_: Checked out

**Hold Expired**:
The state of a book that was requested but not picked up in time, causing the library to cancel the hold and reshelve the book.
_Avoid_: Disappeared hold, canceled hold

## Relationships

- A **Weekly Hold Limit** applies to the total number of books moved from **Backlog** to **On Hold** during a single weekly scheduling run.
- A **Duplicate Candidate** always lands in the **Pending** tab so human reviewers can verify if it's truly a duplicate.
- A **Submitter** provides the book recommendation; later, they collectively provide a single **Rating**.
- A book on hold becomes **Received** only if the checkouts API confirms it was checked out; otherwise it is **Hold Expired**.

## Example dialogue

> **Dev:** "Do we need separate rating columns for Brian and Kelsey?"
> **Domain expert:** "No. They read to their daughter and decide on a single **Rating** as a team."

> **Dev:** "A book disappeared from the Holds API. Should I mark it as Received?"
> **Domain expert:** "Only if it appears in the Checkouts API. Otherwise, mark it **Hold Expired**."

## Flagged ambiguities

- "weekly_hold_limit" was ambiguous (rate limit vs concurrency limit) - resolved: it is a rate limit to build a staggered pipeline of books.
- "Rated tab" vs "Read tab" - resolved: "Read" is the canonical term.
- Duplicate handling ("suppress" vs "flag") - resolved: always flag as a duplicate in the Pending tab to provide transparency to reviewers.
- "User 1 / User 2" vs "Submitter" - resolved: dropped "User". Brian and Kelsey are "Submitters", and they provide a single team "Rating".
- Disappearing holds ("Received" vs "Expired") - resolved: verify with checkouts API.
