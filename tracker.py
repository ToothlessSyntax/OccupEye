"""Tiny centroid tracker that detects when a person crosses a line."""
import math


class Track:
    __slots__ = ("id", "cx", "cy", "missing", "side")

    def __init__(self, tid, cx, cy):
        self.id = tid
        self.cx = cx
        self.cy = cy
        self.missing = 0
        self.side = 0          # -1 = before line, +1 = after line, 0 = unknown


class LineCounter:
    """
    Tracks people between frames and reports line crossings.

    update(centroids) -> (n_in, n_out) crossings detected in this frame.
    For a horizontal line, "before" = above the line, "after" = below it.
    For a vertical line,   "before" = left of the line, "after" = right of it.
    """

    def __init__(self, orientation, line_px, deadband, in_direction,
                 max_distance, max_missing):
        self.orientation = orientation
        self.line_px = line_px
        self.deadband = deadband
        self.max_distance = max_distance
        self.max_missing = max_missing
        self.tracks = {}
        self.next_id = 1
        # Moving "after" (down / right) counts as IN when in_direction matches.
        self.in_is_after = in_direction in ("down", "right")

    def _side(self, cx, cy):
        pos = cy if self.orientation == "horizontal" else cx
        if pos < self.line_px - self.deadband:
            return -1
        if pos > self.line_px + self.deadband:
            return 1
        return 0

    def update(self, centroids):
        n_in = n_out = 0
        unmatched = list(range(len(centroids)))

        # Greedy nearest-neighbour matching
        pairs = []
        for tid, t in self.tracks.items():
            for i in unmatched:
                cx, cy = centroids[i]
                pairs.append((math.hypot(cx - t.cx, cy - t.cy), tid, i))
        pairs.sort()

        used_tracks, used_dets = set(), set()
        for dist, tid, i in pairs:
            if dist > self.max_distance:
                break
            if tid in used_tracks or i in used_dets:
                continue
            used_tracks.add(tid)
            used_dets.add(i)
            t = self.tracks[tid]
            cx, cy = centroids[i]
            new_side = self._side(cx, cy)
            if new_side != 0:
                if t.side != 0 and new_side != t.side:
                    moved_after = new_side > t.side
                    if moved_after == self.in_is_after:
                        n_in += 1
                    else:
                        n_out += 1
                t.side = new_side
            t.cx, t.cy, t.missing = cx, cy, 0

        # Unmatched detections become new tracks
        new_ids = set()
        for i in unmatched:
            if i in used_dets:
                continue
            cx, cy = centroids[i]
            t = Track(self.next_id, cx, cy)
            t.side = self._side(cx, cy)
            self.tracks[self.next_id] = t
            new_ids.add(self.next_id)
            self.next_id += 1

        # Age out tracks that were not matched this frame
        for tid in list(self.tracks):
            if tid in used_tracks or tid in new_ids:
                continue
            t = self.tracks[tid]
            t.missing += 1
            if t.missing > self.max_missing:
                del self.tracks[tid]

        return n_in, n_out
