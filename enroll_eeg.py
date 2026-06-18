"""
EEG enrollment (kullanici kaydi) - bir kez calistirilir.
Kullanicinin 5-10 dk'lik EEG kaydindan sablon cikarir, eeg_db'ye yazar.
Yuz tarafindaki create_vector_db.py'nin EEG karsiligi.

Kullanim:
    python enroll_eeg.py <kisi_adi> <kayit.npy> <fs>
Ornek:
    python enroll_eeg.py Doga doga_eeg.npy 250

<kayit.npy>: shape (kanal, ornek) ham EEG. (.npz ise ilk diziyi alir.)
ONEMLI: kayit, giriste kullanilacak cihazla AYNI (kanal sayisi + fs) olmali.
"""
import sys
import numpy as np
import eeg_auth


def load_signal(path):
    if path.endswith(".npz"):
        d = np.load(path, allow_pickle=True)
        return np.asarray(d[d.files[0]], dtype=np.float32)
    return np.load(path).astype(np.float32)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Kullanim: python enroll_eeg.py <kisi_adi> <kayit.npy> <fs>")
        sys.exit(1)
    person, path, fs = sys.argv[1], sys.argv[2], int(sys.argv[3])

    sig = load_signal(path)
    print(f"Yuklendi: {path}  shape={sig.shape}  (kanal, ornek)")
    eeg_auth.enroll(person, sig, fs)
    print(f"OK: '{person}' EEG sablonu kaydedildi -> {eeg_auth.EEG_DB_PATH}")
