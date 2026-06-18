"""
EEG dogrulama modulu (yuz tanimayi destekleyen ikinci faktor / liveness).
Yuz tarafiyla SIMETRIK: enrollment'ta kisinin sablonu saklanir, giriste
yuzun tanidigi kisiyle EEG cosine eslesmesine bakilir.

Akis (Doga'nin tarifi):
  yuz "bu kisi X" der  ->  verify(X, eeg_sinyali)  ->  eslesirse OK

NOT: Ozellik = bant gucu (Welch PSD, 5 bant/kanal). Hafif + hizli (ms).
     FS ve kanal sayisi ENROLLMENT ile GIRIS'te AYNI cihazdan olmali.
"""
import os
import numpy as np
from scipy.signal import welch
import chromadb

# 5 frekans bandi (delta, theta, alpha, beta, gamma)
BANDS = [(0.5, 4), (4, 8), (8, 13), (13, 30), (30, 45)]

EEG_DB_PATH = os.environ.get("EEG_DB_PATH", "eeg_db")
# cosine mesafe esigi: bu degerin ALTI = eslesme. Cihaz/veriye gore ayarla.
EEG_THRESHOLD = float(os.environ.get("EEG_THRESHOLD", "0.25"))
WIN_SEC = float(os.environ.get("EEG_WIN_SEC", "4"))     # pencere uzunlugu (sn)
STEP_SEC = float(os.environ.get("EEG_STEP_SEC", "2"))   # pencere kaydirma (sn) = %50 overlap

_client = chromadb.PersistentClient(path=EEG_DB_PATH)


def _coll():
    return _client.get_or_create_collection(
        name="eeg", metadata={"hnsw:space": "cosine"}
    )


def make_windows(signal, fs, win_sec=WIN_SEC, step_sec=STEP_SEC):
    """signal: (kanal, ornek) ham kayit -> (n_window, kanal, win_ornek)."""
    signal = np.asarray(signal, dtype=np.float32)
    w = int(win_sec * fs)
    s = int(step_sec * fs)
    wins = [signal[:, i:i + w] for i in range(0, signal.shape[1] - w + 1, s)]
    if not wins:                      # kayit bir pencereden kisaysa hepsini kullan
        wins = [signal]
    return np.stack(wins)


def window_features(win, fs):
    """Tek pencere (kanal, ornek) -> bant gucu vektoru (kanal*5)."""
    f, p = welch(win, fs=fs, nperseg=min(256, win.shape[1]), axis=1)
    return np.concatenate(
        [np.log(p[:, (f >= lo) & (f < hi)].sum(1) + 1e-12) for lo, hi in BANDS]
    )


def session_feature(signal, fs):
    """Tum oturumu BIRLESTIR (windowla + ortalama) -> L2-normalize tek vektor."""
    wins = make_windows(signal, fs)
    feats = np.array([window_features(w, fs) for w in wins])
    v = feats.mean(axis=0)            # birlestirme = pencerelerin ortalamasi
    return v / (np.linalg.norm(v) + 1e-12)


def enroll(person, signal, fs):
    """Kullaniciyi kaydet: oturum sinyalinden sablon cikar ve sakla."""
    v = session_feature(signal, fs)
    _coll().upsert(ids=[person], embeddings=[v.tolist()])
    return v


def verify(person, signal, fs):
    """
    Yuzun tanidigi 'person' ile EEG eslesiyor mu?
    return: (eslesti_mi: bool, mesafe: float|None)
       mesafe dusuk = iyi. mesafe < EEG_THRESHOLD ise eslesme.
    """
    v = session_feature(signal, fs)
    got = _coll().get(ids=[person], include=["embeddings"])
    if not got.get("embeddings"):
        return False, None            # bu kisi EEG'de kayitli degil
    tmpl = np.array(got["embeddings"][0], dtype=np.float32)
    dist = 1.0 - float(np.dot(v, tmpl))   # ikisi de L2-norm -> cosine mesafe
    return (dist < EEG_THRESHOLD), dist
