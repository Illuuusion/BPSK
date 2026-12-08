import os
import struct
import time
import zlib
from gnuradio import gr
import numpy as np

SYNC = 0xDEADBEEF
HEADER_FORMAT = "<I I H H I"  # sync (4B), seq (4B), len (2B), flags (2B), crc32 (4B)
HEADER_NO_CRC_FORMAT = "<I I H H"
HEADER_SIZE = 16

FLAG_LAST = 0x0001
FLAG_FILE_INFO = 0x0002


class blk(gr.basic_block):

    def __init__(
        self,
        filepath=":example:",
        payload_size=1024,
    ):
        gr.basic_block.__init__(
            self, name="File Packet Source", in_sig=None, out_sig=[np.int8]
        )
        if filepath == ":kitten:":
            filepath = os.path.join(os.path.dirname(__file__), "assets", "kitten.jpg")
        elif filepath == ":example:":
            filepath = os.__file__
        elif not os.path.isfile(filepath):
            print(f"[TX] File not found: {filepath}. Sending the example file {os.__file__}.")
            filepath = os.__file__

        self.filepath = filepath
        self.payload_size = payload_size

        self.file = open(filepath, "rb")
        self.filename = os.path.basename(filepath).encode("utf-8")
        self.file_size = os.path.getsize(filepath)

        self.seq = 0
        self.packet_count = 0
        self.total_payload = 0
        self.start_time = None
        self.stage = "DATA"

        # 1. Преамбула: 4032 байта (кратна 126 байтам кадра FEC) для захвата АРУ и петель
        self.pending = bytearray(b"\xAA" * 4032)

        # 2. Дублируем пакет с именем файла 3 раза для надёжного старта на RX
        info_pkt = self._pack_frame(
            seq=0, payload=self.filename, flags=FLAG_FILE_INFO
        )
        for _ in range(3):
            self.pending.extend(info_pkt)

        self.seq = 1
        print(
            f"[TX] Ready to transmit: '{os.path.basename(filepath)}' ({self.file_size} bytes)"
        )

    def _pack_frame(self, seq, payload, flags):
        hdr_no_crc = struct.pack(
            HEADER_NO_CRC_FORMAT, SYNC, seq, len(payload), flags
        )
        # Для служебных пакетов защищаем CRC32 и заголовок, и полезную нагрузку
        if flags & (FLAG_FILE_INFO | FLAG_LAST):
            crc = zlib.crc32(hdr_no_crc + payload) & 0xFFFFFFFF
        else:
            crc = zlib.crc32(hdr_no_crc) & 0xFFFFFFFF
        header = struct.pack(
            HEADER_FORMAT, SYNC, seq, len(payload), flags, crc
        )
        return header + payload

    def _fill_next_chunk(self):
        if self.stage == "DATA":
            payload = self.file.read(self.payload_size)
            if payload:
                pkt = self._pack_frame(seq=self.seq, payload=payload, flags=0)
                self.pending.extend(pkt)
                self.seq += 1
                self.packet_count += 1
                self.total_payload += len(payload)
            else:
                self.file.close()
                self.file = None

                # Файл прочитан — отправляем 5 пакетов конца передачи (FLAG_LAST)
                eof_pkt = self._pack_frame(
                    seq=self.seq, payload=b"", flags=FLAG_LAST
                )
                for _ in range(5):
                    self.pending.extend(eof_pkt)

                # Постамбула: 32760 байт (260 кадров FEC), чтобы протолкнуть данные через
                # CC Encoder, Tagged Stream Mux, RRC фильтр и буферы HackRF
                self.pending.extend(b"\x55" * 32760)
                self.stage = "FLUSHING"

                elapsed = time.perf_counter() - self.start_time
                print(
                    f"[TX] File read complete ({self.packet_count} pkts, "
                    f"{self.total_payload} bytes in {elapsed:.2f} s). Flushing SDR buffers..."
                )

    def general_work(self, input_items, output_items):
        out = output_items[0]
        produced = 0

        if self.start_time is None:
            self.start_time = time.perf_counter()

        while produced < len(out):
            if not self.pending and self.stage == "DATA":
                self._fill_next_chunk()

            if self.pending:
                n = min(len(self.pending), len(out) - produced)
                out[produced : produced + n] = np.frombuffer(
                    self.pending[:n], dtype=np.int8
                )
                del self.pending[:n]
                produced += n
            else:
                break

        if produced > 0:
            return produced

        # Когда весь файл и постамбула отданы в граф, ждём опустошения буфера HackRF и выходим
        if self.stage == "FLUSHING" and not self.pending:
            time.sleep(0.4)
            print("[TX] Transmission finished cleanly. Stopping TX flowgraph.")
            self.stage = "DONE"
            return -1

        return -1
