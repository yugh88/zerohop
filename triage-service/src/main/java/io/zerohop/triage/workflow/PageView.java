package io.zerohop.triage.workflow;

import java.util.List;

/** A page of results; {@code next} is a keyset cursor for time-ordered lists (null when there is no more, or for queues). */
public record PageView<T>(List<T> items, int page, int size, long total, String next) {
    public PageView(List<T> items, int page, int size, long total) {
        this(items, page, size, total, null);
    }
}
