import os
import re
import struct
import sys
import time
import zlib
from gnuradio import gr
import numpy as np

# Защита от падения консоли GRC на Windows (cp1252) при выводе любых символов
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

SYNC = 0xDEADBEEF
SYNC_BYTES = struct.pack("<I", SYNC)
HEADER_FORMAT = "<I I H H I"
HEADER_SIZE = 16
MAX_PAYLOAD_SIZE = 4096

FLAG_LAST = 0x0001
FLAG_FILE_INFO = 0x0002


class blk(gr.basic_block):

    def __init__(
        self,
        output_dir="~/gnuradio_received",
        timeout_sec=3.0,
        default_payload_size=1024,
    ):
        gr.basic_block.__init__(
            self, name="File Packet Sink", in_sig=[np.int8], out_sig=None
        )
        self.output_dir = os.path.expanduser(output_dir)
        self.timeout_sec = float(timeout_sec)
        self.default_payload_size = int(default_payload_size)

        self.buf = bytearray()
        self._reset_session()
        print(
            f"[RX] Ready. Waiting for incoming files (saving to: {self.output_dir})..."
        )

    def _reset_session(self):
        if getattr(self, "file", None) is not None:
            try:
                self.file.close()
            except Exception:
                pass
        self.file = None
        self.filename = None
        self.receiving = False
        self.start_time = None
        self.last_data_time = None
        self.last_seq = -1
        self.packet_count = 0
        self.lost_packets = 0
        self.corrupted_headers = 0
        self.zero_padded_bytes = 0
        self.total_payload = 0
        self.last_payload_size = self.default_payload_size

    def _sanitize_filename(self, raw_bytes):
        name = raw_bytes.decode("utf-8", errors="ignore").strip()
        name = os.path.basename(name)
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
        if not name:
            name = f"received_{int(time.time())}.bin"
        return name

    def _start_file(self, filename):
        os.makedirs(self.output_dir, exist_ok=True)
        out_path = os.path.join(self.output_dir, filename)
        self.file = open(out_path, "wb")
        self.filename = filename
        self.receiving = True
        now = time.perf_counter()
        self.start_time = now
        self.last_data_time = now
        self.packet_count = 0
        self.lost_packets = 0
        self.corrupted_headers = 0
        self.zero_padded_bytes = 0
        self.total_payload = 0
        self.last_payload_size = self.default_payload_size
        print(f"\n[RX] >>> Started receiving file: '{filename}'")

    def _finish_file(self, by_timeout=False):
        if self.file is not None:
            self.file.flush()
            self.file.close()
            self.file = None

        # Замер времени строго от начала записи файла до последнего принятого пакета
        end_time = self.last_data_time if by_timeout else time.perf_counter()
        elapsed = max(end_time - self.start_time, 1e-6) if self.start_time else 0.0
        speed_kbs = (self.total_payload / 1024.0) / elapsed if elapsed > 0 else 0.0
        speed_kbps = (self.total_payload * 8.0 / 1000.0) / elapsed if elapsed > 0 else 0.0

        total_expected = self.packet_count + self.lost_packets
        loss_pct = (
            (self.lost_packets / total_expected * 100.0) if total_expected > 0 else 0.0
        )

        status = "FINISHED (BY TIMEOUT)" if by_timeout else "COMPLETE"
        print(f"[RX] <<< Transfer {status}: '{self.filename}'")
        print(f"[RX] Time elapsed : {elapsed:.3f} s")
        print(
            f"[RX] Data written : {self.total_payload} bytes "
            f"({self.total_payload / 1024.0:.2f} KB)"
        )
        print(
            f"[RX] Packets      : {self.packet_count} received, "
            f"{self.lost_packets} lost ({loss_pct:.2f}%)"
        )

        if self.lost_packets > 0 or self.corrupted_headers > 0:
            print(
                f"[RX] [!] WARNING: File contains corrupted or missing bits! "
                f"(CRC errors: {self.corrupted_headers}, "
                f"lost packets: {self.lost_packets}, "
                f"zero-padded: {self.zero_padded_bytes} bytes)"
            )
        else:
            print("[RX] [OK] Data integrity: 100% (no corrupted bits detected).")

        print(f"[RX] Average Speed: {speed_kbs:.2f} KB/s ({speed_kbps:.1f} kbps)")
        print("[RX] Waiting for next transmission...\n")

        self._reset_session()

    def general_work(self, input_items, output_items):
        in_data = input_items[0]
        consumed = len(in_data)

        if consumed > 0:
            self.buf.extend(in_data.tobytes())

        # Если передача оборвалась (не пришло ни одного FLAG_LAST), закрываем файл по таймауту
        if self.receiving and self.last_data_time is not None:
            if (time.perf_counter() - self.last_data_time) > self.timeout_sec:
                if self.total_payload > 0 or self.lost_packets > 0:
                    self._finish_file(by_timeout=True)
                else:
                    self._reset_session()

        while True:
            sync_idx = self.buf.find(SYNC_BYTES)
            if sync_idx == -1:
                if len(self.buf) > 3:
                    del self.buf[:-3]
                break

            if sync_idx > 0:
                del self.buf[:sync_idx]

            if len(self.buf) < HEADER_SIZE:
                break

            sync, seq, payload_len, flags, rx_crc = struct.unpack_from(
                HEADER_FORMAT, self.buf, 0
            )

            # Отсекаем заголовки с поврежденной длиной или флагами
            if payload_len > MAX_PAYLOAD_SIZE or (flags & ~0x0003) != 0:
                if self.receiving:
                    self.corrupted_headers += 1
                    print(
                        f"[RX] [WARNING] Corrupted bits in packet header "
                        f"(invalid len={payload_len} or flags=0x{flags:04X})!"
                    )
                del self.buf[:4]
                continue

            total_packet_len = HEADER_SIZE + payload_len
            if len(self.buf) < total_packet_len:
                break

            payload = bytes(self.buf[HEADER_SIZE:total_packet_len])

            # Проверка CRC32: поддерживаем как CRC только заголовка, так и CRC всего пакета
            hdr_no_crc = self.buf[:12]
            crc_hdr_only = zlib.crc32(hdr_no_crc) & 0xFFFFFFFF
            crc_full = zlib.crc32(hdr_no_crc + payload) & 0xFFFFFFFF

            if flags & (FLAG_FILE_INFO | FLAG_LAST):
                crc_valid = (rx_crc == crc_full)
            else:
                crc_valid = (rx_crc == crc_hdr_only) or (rx_crc == crc_full)

            if not crc_valid:
                if self.receiving:
                    self.corrupted_headers += 1
                    print(
                        f"[RX] [WARNING] Corrupted bits detected in packet "
                        f"(CRC32 mismatch near seq={seq})!"
                    )
                del self.buf[:4]
                continue

            # Пакет прошёл проверку CRC — удаляем его из входного буфера
            del self.buf[:total_packet_len]

            # 1. Пакет с именем файла (FLAG_FILE_INFO, seq=0)
            if flags & FLAG_FILE_INFO:
                filename = self._sanitize_filename(payload)
                if not self.receiving:
                    self._start_file(filename)
                    self.last_seq = 0
                elif self.total_payload == 0 and self.filename == filename:
                    # Пришёл дубликат FLAG_FILE_INFO до начала данных — обновляем время старта
                    self.start_time = time.perf_counter()
                    self.last_data_time = self.start_time
                    self.last_seq = 0
                continue

            # 2. Пакет конца файла (FLAG_LAST)
            if flags & FLAG_LAST:
                if self.receiving:
                    if self.last_seq >= 0 and seq > self.last_seq + 1:
                        missed = seq - self.last_seq - 1
                        pad_bytes = missed * self.last_payload_size
                        self.file.write(b"\x00" * pad_bytes)
                        self.total_payload += pad_bytes
                        self.zero_padded_bytes += pad_bytes
                        self.lost_packets += missed
                        print(
                            f"[RX] [WARNING] Missing packets at EOF: {missed} "
                            f"(seq {self.last_seq + 1}..{seq - 1}). Zero-padded ({pad_bytes} bytes)."
                        )
                    self.last_data_time = time.perf_counter()
                    self._finish_file(by_timeout=False)
                continue

            # 3. Пакет с данными файла (seq >= 1)
            if not self.receiving:
                fallback_name = f"received_{int(time.time())}.bin"
                self._start_file(fallback_name)
                self.last_seq = 0

            # Отбрасываем возможные дубликаты
            if seq <= self.last_seq:
                continue

            # Если есть пропуск номеров seq — заполняем потерянные пакеты нулями
            if self.last_seq >= 0 and seq > self.last_seq + 1:
                missed = seq - self.last_seq - 1
                pad_size = (
                    len(payload)
                    if len(payload) == self.default_payload_size
                    else self.last_payload_size
                )
                pad_bytes = missed * pad_size
                self.file.write(b"\x00" * pad_bytes)
                self.total_payload += pad_bytes
                self.zero_padded_bytes += pad_bytes
                self.lost_packets += missed

                if self.last_seq == 0:
                    print(
                        f"[RX] [WARNING] Lost initial file packets (seq 1..{seq - 1}, {missed} pkts)! "
                        f"File header replaced with zeros ({pad_bytes} bytes)."
                    )
                else:
                    print(
                        f"[RX] [WARNING] Corrupted/missing data: missed {missed} "
                        f"packet(s) (seq {self.last_seq + 1}..{seq - 1}), zero-padded ({pad_bytes} bytes)."
                    )

            self.last_seq = seq
            if len(payload) > 0:
                self.last_payload_size = len(payload)
            self.file.write(payload)
            self.total_payload += len(payload)
            self.packet_count += 1
            self.last_data_time = time.perf_counter()

        self.consume(0, consumed)
        return 0
