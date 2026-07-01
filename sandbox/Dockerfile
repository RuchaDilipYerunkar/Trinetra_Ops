# Lightweight "digital twin" node image — Trinetra Ops, Phase 4.
#
# Used for both twin-hub and twin-branch containers. Carries just enough
# networking tooling (iproute2 for tc netem impairment, iputils for ping)
# to let the backend induce realistic link degradation and measure
# reachability before/after a proposed fix — a stand-in for the full
# Containerlab + Batfish digital twin described in the architecture.

FROM alpine:3.20

RUN apk add --no-cache iproute2 iputils busybox-extras bash

# Keep the container alive so the backend can `docker exec` into it on demand.
CMD ["sleep", "infinity"]
