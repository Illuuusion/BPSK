#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: Not titled yet
# GNU Radio version: 3.10.12.0

from gnuradio import blocks
from gnuradio import digital
from gnuradio import fec
from gnuradio import filter
from gnuradio.filter import firdes
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
from gnuradio import soapy
import TX_epy_block_0_0 as epy_block_0_0  # embedded python block
import threading




class TX(gr.top_block):

    def __init__(self):
        gr.top_block.__init__(self, "Not titled yet", catch_exceptions=True)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.squelch_thresh = squelch_thresh = -35.0
        self.sps = sps = 4
        self.samp_rate = samp_rate = 3000000
        self.freq = freq = 2500000000
        self.filename5 = filename5 = r"C:\Users\Kirill\Downloads\PlutoSDR-M2k-USB-Drivers.exe"
        self.filename4 = filename4 = r"C:\Users\Kirill\Downloads\ChromeSetup.exe"
        self.filename3 = filename3 = r"C:\Users\Kirill\Desktop\memnaya\lain.jpg"
        self.filename2 = filename2 = r'C:\Users\Kirill\Desktop\memnaya\kotik1.mp4'
        self.filename1 = filename1 = ":kitten:"
        self.cc_enc = cc_enc = fec.cc_encoder_make((126*8),7, 2, [79, 109], 0, fec.CC_TERMINATED, False)
        self.BPSK = BPSK = digital.constellation_bpsk().base()
        self.BPSK.set_npwr(1.0)

        ##################################################
        # Blocks
        ##################################################

        self.soapy_hackrf_sink_0 = None
        dev = 'driver=hackrf'
        stream_args = ''
        tune_args = ['']
        settings = ['']

        self.soapy_hackrf_sink_0 = soapy.sink(dev, "fc32", 1, '',
                                  stream_args, tune_args, settings)
        self.soapy_hackrf_sink_0.set_sample_rate(0, samp_rate)
        self.soapy_hackrf_sink_0.set_bandwidth(0, samp_rate)
        self.soapy_hackrf_sink_0.set_frequency(0, freq)
        self.soapy_hackrf_sink_0.set_gain(0, 'AMP', False)
        self.soapy_hackrf_sink_0.set_gain(0, 'VGA', min(max(16, 0.0), 47.0))
        self.root_raised_cosine_filter_0_0 = filter.interp_fir_filter_ccf(
            sps,
            firdes.root_raised_cosine(
                sps,
                samp_rate,
                (samp_rate/sps),
                0.35,
                (11*sps)))
        self.fec_extended_encoder_0 = fec.extended_encoder(encoder_obj_list=cc_enc, threading='ordinary', puncpat='11')
        self.epy_block_0_0 = epy_block_0_0.blk(filepath=filename1, payload_size=1024)
        self.epy_block_0_0.set_block_alias("File Packet Source")
        self.digital_scrambler_bb_0 = digital.scrambler_bb(0x8A, 0x7F, 7)
        self.digital_diff_encoder_bb_0 = digital.diff_encoder_bb(2, digital.DIFF_DIFFERENTIAL)
        self.digital_chunks_to_symbols_xx_0 = digital.chunks_to_symbols_bc([-1+0j, 1+0j], 1)
        self.blocks_vector_source_x_0 = blocks.vector_source_b((1, 1, 1, 0, 1, 0, 1, 1, 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1, 1, 0, 1, 0, 1, 1, 1, 1, 0, 0, 0, 0, 1), True, 1, [])
        self.blocks_tagged_stream_mux_0 = blocks.tagged_stream_mux(gr.sizeof_char*1, 'packet_len', 0)
        self.blocks_stream_to_tagged_stream_0_1 = blocks.stream_to_tagged_stream(gr.sizeof_char, 1, cc_enc.get_output_size(), "packet_len")
        self.blocks_stream_to_tagged_stream_0_0 = blocks.stream_to_tagged_stream(gr.sizeof_char, 1, 32, "packet_len")
        self.blocks_repack_bits_bb_0 = blocks.repack_bits_bb(8, 1, "", False, gr.GR_LSB_FIRST)
        self.blocks_multiply_const_vxx_0 = blocks.multiply_const_cc(0.5)


        ##################################################
        # Connections
        ##################################################
        self.connect((self.blocks_multiply_const_vxx_0, 0), (self.soapy_hackrf_sink_0, 0))
        self.connect((self.blocks_repack_bits_bb_0, 0), (self.digital_scrambler_bb_0, 0))
        self.connect((self.blocks_stream_to_tagged_stream_0_0, 0), (self.blocks_tagged_stream_mux_0, 0))
        self.connect((self.blocks_stream_to_tagged_stream_0_1, 0), (self.blocks_tagged_stream_mux_0, 1))
        self.connect((self.blocks_tagged_stream_mux_0, 0), (self.digital_diff_encoder_bb_0, 0))
        self.connect((self.blocks_vector_source_x_0, 0), (self.blocks_stream_to_tagged_stream_0_0, 0))
        self.connect((self.digital_chunks_to_symbols_xx_0, 0), (self.root_raised_cosine_filter_0_0, 0))
        self.connect((self.digital_diff_encoder_bb_0, 0), (self.digital_chunks_to_symbols_xx_0, 0))
        self.connect((self.digital_scrambler_bb_0, 0), (self.fec_extended_encoder_0, 0))
        self.connect((self.epy_block_0_0, 0), (self.blocks_repack_bits_bb_0, 0))
        self.connect((self.fec_extended_encoder_0, 0), (self.blocks_stream_to_tagged_stream_0_1, 0))
        self.connect((self.root_raised_cosine_filter_0_0, 0), (self.blocks_multiply_const_vxx_0, 0))


    def get_squelch_thresh(self):
        return self.squelch_thresh

    def set_squelch_thresh(self, squelch_thresh):
        self.squelch_thresh = squelch_thresh

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.root_raised_cosine_filter_0_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, (self.samp_rate/self.sps), 0.35, (11*self.sps)))

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.root_raised_cosine_filter_0_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, (self.samp_rate/self.sps), 0.35, (11*self.sps)))
        self.soapy_hackrf_sink_0.set_sample_rate(0, self.samp_rate)
        self.soapy_hackrf_sink_0.set_bandwidth(0, self.samp_rate)

    def get_freq(self):
        return self.freq

    def set_freq(self, freq):
        self.freq = freq
        self.soapy_hackrf_sink_0.set_frequency(0, self.freq)

    def get_filename5(self):
        return self.filename5

    def set_filename5(self, filename5):
        self.filename5 = filename5

    def get_filename4(self):
        return self.filename4

    def set_filename4(self, filename4):
        self.filename4 = filename4

    def get_filename3(self):
        return self.filename3

    def set_filename3(self, filename3):
        self.filename3 = filename3

    def get_filename2(self):
        return self.filename2

    def set_filename2(self, filename2):
        self.filename2 = filename2

    def get_filename1(self):
        return self.filename1

    def set_filename1(self, filename1):
        self.filename1 = filename1
        self.epy_block_0_0.filepath = self.filename1

    def get_cc_enc(self):
        return self.cc_enc

    def set_cc_enc(self, cc_enc):
        self.cc_enc = cc_enc

    def get_BPSK(self):
        return self.BPSK

    def set_BPSK(self, BPSK):
        self.BPSK = BPSK




def main(top_block_cls=TX, options=None):
    tb = top_block_cls()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        sys.exit(0)

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    tb.start()
    tb.flowgraph_started.set()

    tb.wait()


if __name__ == '__main__':
    main()
