---
content_type: TOPIC
description: How the columns of a delivery schedule fit together
meta:
  arbitrary: key-value pairs
subtitle: null
title: Reading a delivery schedule
uuid: 4d833e14-c954-4879-80c3-d841528fa2da
---

A delivery schedule is a list of the stops a driver makes in a day. Each row is one stop, and each column answers one question about it.

# The columns

## Where and when

- Stop: the order the driver visits the places.
- Dock: the bay the driver unloads at.
- ETA: the estimated time of arrival.

### What to unload

- Qty: how many pallets or parcels to unload.
- Notes: instructions for the stop.

#### Notes you will see often

1. RTD: return to depot.
2. Sign required: collect the receiver's signature.
3. Call ahead: phone the receiver before arriving.

# The route

Each leg of the route links one stop to the next. The diagram shows a day with three stops after the depot, and the time each leg takes.

<c-picture src="../images/graph1.drawio.svg" alt="A route from the depot through three stops" title="Route from the depot to three stops"></c-picture>

A short video shows a driver working through a schedule.

<c-youtube video_id="IjfSA3kMQP0" video_title="Working through a delivery schedule">
</c-youtube>

When you are ready, test what you have read in <c-content-link path="../3. quiz/form.md">the Mid course Quiz</c-content-link>.

<c-admonition type="note" title="Check the window">

An arrival window is the earliest and latest time a receiver will accept a delivery.

- Arrive inside the window.
- Warn dispatch early if you will miss it.
- Record the actual time on the proof-of-delivery slip.

</c-admonition>
