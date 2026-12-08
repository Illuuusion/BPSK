import numpy as np
from gnuradio import gr
import pmt


class blk(gr.basic_block):
    """
    Быстрый векторизованный Tag-Based Deframer (без вызовов get_tags_in_window внутри цикла)
    """

    def __init__(self, sync_tag="sync_found", payload_len=2028):
        gr.basic_block.__init__(
            self, name="Tag Deframer", in_sig=[np.int8], out_sig=[np.int8]
        )
        self.sync_tag = pmt.intern(sync_tag)
        self.len_tag = pmt.intern("packet_len")
        self.payload_len = int(payload_len)
        self.len_pmt = pmt.from_long(self.payload_len)
        self.state = 0
        self.bytes_copied = 0

    def general_work(self, input_items, output_items):
        in_data = input_items[0]
        out = output_items[0]
        n_in = len(in_data)
        n_out = len(out)

        if n_in == 0 or n_out == 0:
            return 0

        # Запрашиваем все теги в буфере ОДИН раз за вызов general_work
        nread = self.nitems_read(0)
        nwritten = self.nitems_written(0)
        tags = self.get_tags_in_window(0, 0, n_in, self.sync_tag)
        tag_offsets = [int(t.offset - nread) for t in tags]
        tag_idx = 0
        n_tags = len(tag_offsets)

        consumed = 0
        produced = 0

        while consumed < n_in and produced < n_out:
            if self.state == 0:
                # Пропускаем уже пройденные теги
                while tag_idx < n_tags and tag_offsets[tag_idx] < consumed:
                    tag_idx += 1

                if tag_idx < n_tags:
                    consumed = tag_offsets[tag_idx]
                    tag_idx += 1
                    self.state = 1
                    self.bytes_copied = 0
                else:
                    consumed = n_in
                    break

            elif self.state == 1:
                to_copy = min(
                    self.payload_len - self.bytes_copied,
                    n_in - consumed,
                    n_out - produced,
                )
                if to_copy > 0:
                    if self.bytes_copied == 0:
                        self.add_item_tag(
                            0, nwritten + produced, self.len_tag, self.len_pmt
                        )
                    out[produced : produced + to_copy] = in_data[
                        consumed : consumed + to_copy
                    ]
                    consumed += to_copy
                    produced += to_copy
                    self.bytes_copied += to_copy

                if self.bytes_copied == self.payload_len:
                    self.state = 0

                if to_copy == 0:
                    break

        self.consume(0, consumed)
        return produced