"""A Textual frame must be one write, not one per chunk."""
from __future__ import annotations

import io

from textual._ansi_sequences import SYNC_END, SYNC_START


def test_textual_frame_is_one_queue_entry():
    # Patch once, the way Spektr.__init__ does.
    from spektr_audio.ui.app import _coalesce_sync_frames

    _coalesce_sync_frames()

    from textual.drivers._writer_thread import WriterThread

    writer = WriterThread(io.StringIO())
    writer.write(SYNC_START)
    writer.write("aaa")
    writer.write("bbb")
    writer.write(SYNC_END)
    assert writer._queue.qsize() == 1, (
        f"one Textual frame must be one queue entry, got {writer._queue.qsize()}"
    )
    queued = writer._queue.get_nowait()
    assert queued == SYNC_START + "aaa" + "bbb" + SYNC_END


def test_direct_payload_passes_through_untouched():
    from spektr_audio.ui.app import _coalesce_sync_frames

    _coalesce_sync_frames()
    from textual.drivers._writer_thread import WriterThread

    writer = WriterThread(io.StringIO())
    payload = SYNC_START + "picture" + SYNC_END
    writer.write(payload)
    assert writer._queue.qsize() == 1
    assert writer._queue.get_nowait() == payload
