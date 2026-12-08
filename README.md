# BPSK

Передача файлов через GNU Radio с модуляцией BPSK, скремблером и свёрточным кодом со скоростью 1/2. Передатчик использует HackRF, приёмник — PlutoSDR.

1. Откройте `RX.grc` и `TX.grc` в GNU Radio Companion 3.10 с модулями FEC, SoapySDR для HackRF и IIO для PlutoSDR.
2. Укажите адрес своего PlutoSDR в блоке **PlutoSDR Source**. Проверьте, что частота `freq` и частота дискретизации `samp_rate` совпадают на приёме и передаче.
3. Запустите сначала `RX.grc`, затем `TX.grc`. Передатчик отправит `assets/kitten.jpg`, а приёмник сохранит его в `~/gnuradio_received`. Для передачи другого файла поменяйте `filename1` в `TX.grc`.

Фото **Orange-white kitten** снято ZooFari и передано автором в общественное достояние. В проект включена уменьшенная версия. [Источник на Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Orange-white_kitten.jpg).
