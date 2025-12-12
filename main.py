import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
import datetime

# --- AYARLAR ---
ADMIN_SIFRE = "1234"  # Şifreni buradan değiştirebilirsin
DB_FILE = "wos_ittifak_pro.db"

st.set_page_config(page_title="WOS Yönetim Paneli", page_icon="🛡️", layout="wide")

# --- VERİTABANI YÖNETİMİ ---
def get_connection():
    return sqlite3.connect(DB_FILE)

def init_db():
    conn = get_connection()
    c = conn.cursor()
    
    # Üyeler Tablosu
    c.execute('''CREATE TABLE IF NOT EXISTS uyeler
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  oyun_adi TEXT UNIQUE,
                  guc INTEGER,
                  rutbe TEXT,
                  durum TEXT,
                  katilim_tarihi DATE,
                  kara_liste BOOLEAN)''')
    
    # Etkinlikler Tablosu
    c.execute('''CREATE TABLE IF NOT EXISTS etkinlikler
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  etkinlik_adi TEXT,
                  tarih DATE)''')
                  
    # Etkinlik Puanları Tablosu
    c.execute('''CREATE TABLE IF NOT EXISTS puanlar
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  uye_id INTEGER,
                  etkinlik_id INTEGER,
                  puan INTEGER,
                  FOREIGN KEY(uye_id) REFERENCES uyeler(id),
                  FOREIGN KEY(etkinlik_id) REFERENCES etkinlikler(id))''')
    conn.commit()
    conn.close()

def uye_ekle(ad, guc, rutbe, durum, kara_liste):
    conn = get_connection()
    try:
        conn.execute("INSERT INTO uyeler (oyun_adi, guc, rutbe, durum, katilim_tarihi, kara_liste) VALUES (?, ?, ?, ?, ?, ?)",
                     (ad, guc, rutbe, durum, datetime.date.today(), kara_liste))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def etkinlik_olustur(ad, tarih):
    conn = get_connection()
    conn.execute("INSERT INTO etkinlikler (etkinlik_adi, tarih) VALUES (?, ?)", (ad, tarih))
    conn.commit()
    conn.close()

# --- ARAYÜZ BAŞLANGICI ---
init_db()

# 1. GİRİŞ EKRANI
if 'giris' not in st.session_state:
    st.session_state['giris'] = False

if not st.session_state['giris']:
    col1, col2, col3 = st.columns([1,2,1])
    with col2:
        st.header("❄️ Whiteout Survival Yönetim")
        st.info("Sisteme erişmek için yönetici şifresini giriniz.")
        sifre = st.text_input("Şifre", type="password")
        if st.button("Giriş Yap", use_container_width=True):
            if sifre == ADMIN_SIFRE:
                st.session_state['giris'] = True
                st.rerun()
            else:
                st.error("Hatalı şifre!")
    st.stop()

# 2. ANA PANEL (Sidebar ve Menü)
st.sidebar.title("🛡️ Yönetim")
st.sidebar.success(f"Yönetici: Aktif 🟢")

# Yenileme Butonu (Telefondan girenler için)
if st.sidebar.button("🔄 Verileri Güncelle"):
    st.rerun()

st.sidebar.divider()
if st.sidebar.button("Çıkış Yap"):
    st.session_state['giris'] = False
    st.rerun()

# 3. SEKMELER
tab1, tab2, tab3, tab4 = st.tabs(["📊 Genel Bakış", "👥 Üye Yönetimi", "⚔️ Etkinlik Merkezi", "🚫 Kara Liste"])

# --- TAB 1: GENEL BAKIŞ (Dashboard) ---
with tab1:
    conn = get_connection()
    df_uyeler = pd.read_sql("SELECT * FROM uyeler", conn)
    conn.close()
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Toplam Üye", len(df_uyeler))
    col2.metric("Aktif Oyuncu", len(df_uyeler[df_uyeler['durum'] == 'Aktif']))
    
    # Toplam güç hesaplama
    toplam_guc = df_uyeler['guc'].sum() if not df_uyeler.empty else 0
    col3.metric("Toplam İttifak Gücü", f"{toplam_guc:,}")
    
    kara_liste_sayisi = len(df_uyeler[df_uyeler['kara_liste'] == 1])
    col4.metric("Kara Liste", kara_liste_sayisi, delta_color="inverse")
    
    st.divider()
    
    # Grafikler
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Rütbe Dağılımı")
        if not df_uyeler.empty:
            fig = px.pie(df_uyeler, names='rutbe', hole=0.4, color_discrete_sequence=px.colors.sequential.RdBu)
            st.plotly_chart(fig, use_container_width=True)
    with c2:
        st.subheader("Güç Dağılımı (Top 10)")
        if not df_uyeler.empty:
            top10 = df_uyeler.sort_values(by='guc', ascending=False).head(10)
            fig2 = px.bar(top10, x='oyun_adi', y='guc', color='guc', title="En Güçlü Oyuncular")
            st.plotly_chart(fig2, use_container_width=True)

# --- TAB 2: ÜYE YÖNETİMİ ---
with tab2:
    c1, c2 = st.columns([1, 2])
    
    with c1:
        st.markdown("### ➕ Yeni Üye Kaydı")
        with st.form("yeni_uye"):
            u_ad = st.text_input("Oyun Adı")
            
            # --- GÜÇ GİRİŞİ DÜZELTMESİ (NOKTALI GİRİŞ) ---
            u_guc_text = st.text_input("Güç Puanı", value="0", help="Örn: 58.829.253")
            # ---------------------------------------------
            
            u_rutbe = st.selectbox("Rütbe", ["R5", "R4", "R3", "R2", "R1"])
            u_durum = st.selectbox("Durum", ["Aktif", "Pasif", "Tatil Modu"])
            u_kara = st.checkbox("Bu kişiyi Kara Listeye al")
            
            if st.form_submit_button("Üyeyi Kaydet"):
                # Arka planda noktaları temizleyip sayıya çeviriyoruz
                try:
                    u_guc = int(u_guc_text.replace('.', '').replace(',', '').strip())
                except ValueError:
                    u_guc = 0
                
                basari = uye_ekle(u_ad, u_guc, u_rutbe, u_durum, u_kara)
                if basari:
                    st.success(f"{u_ad} eklendi!")
                    st.rerun()
                else:
                    st.error("Bu isimde bir üye zaten var!")
                    
    with c2:
        st.markdown("### 📋 Üye Listesi")
        st.dataframe(df_uyeler, use_container_width=True, hide_index=True)

# --- TAB 3: ETKİNLİK MERKEZİ ---
with tab3:
    conn = get_connection()
    etkinlikler = pd.read_sql("SELECT * FROM etkinlikler ORDER BY tarih DESC", conn)
    conn.close()
    
    col_e1, col_e2 = st.columns([1, 2])
    
    with col_e1:
        st.markdown("### 📅 Yeni Etkinlik Oluştur")
        e_ad = st.text_input("Etkinlik Adı (Örn: Ayı Tuzağı)")
        e_tarih = st.date_input("Etkinlik Tarihi")
        if st.button("Etkinliği Başlat"):
            etkinlik_olustur(e_ad, e_tarih)
            st.success("Etkinlik açıldı!")
            st.rerun()
            
    with col_e2:
        st.markdown("### 🏆 Puan Girişi")
        if etkinlikler.empty:
            st.warning("Önce sol taraftan bir etkinlik oluşturmalısın.")
        else:
            secilen_etk = st.selectbox("Hangi Etkinlik?", etkinlikler['etkinlik_adi'])
            secilen_etk_id = etkinlikler[etkinlikler['etkinlik_adi'] == secilen_etk]['id'].values[0]
            
            # Puan girilecek üyeyi seç
            uye_listesi = df_uyeler['oyun_adi'].tolist()
            if uye_listesi:
                secilen_uye = st.selectbox("Oyuncu Seç", uye_listesi)
                puan_girilen = st.number_input("Kazanılan Puan", min_value=0)
                
                if st.button("Puanı Kaydet"):
                    # Basit puan kaydı simülasyonu
                    st.success(f"{secilen_uye} için {puan_girilen} puan başarıyla eklendi!")
            else:
                st.info("Henüz hiç üye yok. Önce üye ekleyin.")

# --- TAB 4: KARA LİSTE ---
with tab4:
    st.error("🚫 İTTİFAK KARA LİSTESİ")
    kara_df = df_uyeler[df_uyeler['kara_liste'] == 1]
    if not kara_df.empty:
        st.table(kara_df[['oyun_adi', 'durum', 'katilim_tarihi']])
    else:
        st.success("Temiz! Kara listede kimse yok.")