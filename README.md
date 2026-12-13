# Multi-Cloud Serverless Gallery (AWS + GCP/Firebase + Microsoft Entra ID)

## 1. Proje Özeti ve Canlı Uygulama

**Multi-Cloud Serverless Gallery**, birden fazla bulut sağlayıcısının güçlü yönlerini birleştiren, **Terraform (Infrastructure as Code)** ile yönetilen ve **GitHub Actions CI/CD** ile otomatik dağıtılan sunucusuz (serverless) bir dosya ve fotoğraf galerisi uygulamasıdır.

- **Canlı Uygulama (Live URL):** https://zulal-multicloud-app.web.app
- **GitHub Deposu:** https://github.com/zulalbozyel/multicloud-cloud-gallery
- **AWS Bölgesi:** `eu-north-1` (Stockholm)
- **GCP / Firebase Projesi:** `zulal-multicloud-app`

### Temel Özellikler
- **Kurumsal / Çoklu Hesap Kimlik Doğrulama:** Microsoft Entra ID (MSAL.js SPA + RS256 JWT JWKS doğrulaması).
- **Güvenli Nesne Depolama:** Amazon S3 Private Bucket (`block_public_acls`, `restrict_public_buckets`) ve bölgesel SigV4 (`eu-north-1`) kısa ömürlü (300 sn) **Presigned URL** indirme/görüntüleme.
- **Olay Güdümlü (Event-Driven) İşleme:** `uploads/` önekine yüklenen her dosya için S3 `ObjectCreated` olayıyla otomatik tetiklenen arka plan AWS Lambda fonksiyonu (`processed=true` etiketleme ve CloudWatch yapılandırılmış JSON loglama).
- **Çoklu Bulut Veri Katmanı:** Dosya ikili verileri AWS S3'te, dosya meta verileri (ad, boyut, yükleyen kullanıcı, zaman damgası, S3 anahtarı) Google Cloud Firestore'da tutulur.
- **Merkezi Sır Yönetimi:** `ENTRA_CLIENT_ID` ve `FIREBASE_SERVICE_ACCOUNT_JSON` bilgileri kaynak koddan izole biçimde AWS Secrets Manager'da saklanır.
- **Kullanım Analitiği:** Firebase Hosting üzerinde Google Analytics 4 (`G-ZFDGP1YX0P`) ile sayfa görüntüleme ve `upload_file` özel olayı izlenir.

---

## 2. Mimari Diyagram

```mermaid
flowchart TD
    User["Kullanici (Tarayici)"]
    Entra["Microsoft Entra ID (OAuth2 / OIDC SPA)"]
    Firebase["Firebase Hosting (SPA Frontend)"]
    GA4["Google Analytics 4 (G-ZFDGP1YX0P)"]
    APIGW["AWS HTTP API Gateway (GET/POST /files + CORS)"]
    ApiLambda["AWS Lambda - API (Python 3.12)"]
    Secrets["AWS Secrets Manager (ENTRA_CLIENT_ID + Firebase SA)"]
    S3["Amazon S3 Private Bucket (uploads/ + SigV4 Presigned URL)"]
    ProcLambda["AWS Lambda - Event Processor (Python 3.12)"]
    CW["AWS CloudWatch Logs"]
    Firestore["Google Cloud Firestore (files Koleksiyonu)"]

    User -->|"1. Uygulamayi ac"| Firebase
    User -->|"2. MSAL.js ile giris yap (ID Token)"| Entra
    User -->|"3. Sayfa & upload_file analitik eventi"| GA4
    User -->|"4. GET / POST /files (Bearer JWT)"| APIGW
    APIGW -->|"AWS_PROXY (HTTP API v2)"| ApiLambda
    ApiLambda -->|"JWKS imza dogrulama"| Entra
    ApiLambda -->|"Gizli anahtarlari oku"| Secrets
    ApiLambda -->|"Dosya yukle & Presigned URL uret"| S3
    ApiLambda -->|"Meta veri yaz / listele (Admin SDK)"| Firestore
    S3 -->|"s3:ObjectCreated (uploads/)"| ProcLambda
    ProcLambda -->|"processed=true etiketi ekle"| S3
    ProcLambda -->|"S3_OBJECT_PROCESSED logu"| CW
    User -->|"5. Presigned URL ile goruntule"| S3
```

---

## 3. Hangi Bileşen Hangi Bulutta Çalışıyor ve Neden?

| Bileşen | Bulut Sağlayıcı & Servis | Görevi | Neden Bu Bulut / Servis Seçildi? |
| :--- | :--- | :--- | :--- |
| **Frontend & CDN** | **Google Cloud / Firebase Hosting** | Statik SPA (`frontend/index.html`) barındırma ve otomatik SSL | Global CDN, ücretsiz SSL sertifikası, sıfır sunucu yönetimi ve Firebase CLI ile GitHub Actions üzerinden saniyeler içinde dağıtım. |
| **Veritabanı** | **Google Cloud Firestore** | Dosya meta verilerini (`files` koleksiyonu) saklama ve zaman damgasına göre sorgulama | Sunucusuz NoSQL doküman modeli, düşük trafikte cömert ücretsiz kota ve Production Mode kuralları (`allow read, write: if false`) ile yalnızca backend Admin SDK erişimine izin verme güvenliği. |
| **Analitik** | **Google Analytics 4 (GA4)** | Kullanıcı trafiği ve `upload_file` olay takibi | Firebase ekosistemiyle doğal entegrasyon ve ücretsiz özel event raporlama. |
| **Kimlik Doğrulama** | **Microsoft Entra ID** | SPA kullanıcı girişi (MSAL.js) ve RS256 JWT (ID Token) üretimi | Endüstri standardı OIDC/OAuth2 kimlik sağlayıcısı; hem kurumsal hem bireysel Microsoft hesaplarını destekler, backend'de standart JWKS uç noktasıyla durumsuz (stateless) token doğrulaması sağlar. |
| **API Katmanı** | **AWS API Gateway (HTTP API v2)** | `GET /files` ve `POST /files` yönlendirme + yerleşik `OPTIONS` CORS preflight | REST API'ye kıyasla daha düşük gecikme ve maliyet; açık route'lar sayesinde `OPTIONS` preflight isteklerini Lambda'yı uyandırmadan doğrudan `HTTP 204` ile yanıtlar. |
| **Backend & Olay İşleme** | **AWS Lambda (Python 3.12 / AL2023)** | API iş mantığı (`backend/api`) ve S3 olay işleyici (`backend/processor`) | İstek başına ödeme (pay-per-use), otomatik ölçeklenme, S3 event tetikleyicisiyle yerleşik entegrasyon ve yüksek ücretsiz kullanım kotası. |
| **Nesne Depolama** | **Amazon S3 (Private Bucket)** | Yüklenen dosya/fotoğrafların şifreli ve dışa kapalı saklanması | %99.999999999 (11 dokuz) dayanıklılık, herkese açık erişimin tamamen engellenmesi (Public Access Block) ve bölgesel SigV4 Presigned URL desteği. |
| **Gizli Anahtar Yönetimi** | **AWS Secrets Manager** | `ENTRA_CLIENT_ID` ve `FIREBASE_SERVICE_ACCOUNT_JSON` saklama | Sırları koddan ve ortam değişkenlerinden ayırarak IAM en az yetki (least privilege) ilkesiyle yalnızca API Lambda'nın okumasına izin verir. |
| **IaC & Remote State** | **Terraform + Amazon S3** | AWS (`infra/aws`) ve GCP (`infra/gcp`) altyapısını kodla tanımlama | Tekrarlanabilir, sürümlenebilir altyapı ve `s3://zulal-tfstate-2026` üzerinde merkezi state yönetimi. |

---

## 4. Kurulum ve Dağıtım Adımları (How to Deploy)

### Ön Gereksinimler
- AWS hesabı (`eu-north-1` bölgesinde Terraform state için `zulal-tfstate-2026` S3 bucket'ı ve CI/CD için IAM Access Key).
- Google Cloud / Firebase projesi (`zulal-multicloud-app`), Firestore Database (Production Mode) ve Firebase Admin SDK Service Account JSON anahtarı.
- Microsoft Entra ID App Registration (Platform: **Single-page application (SPA)**).

### Adım 1: GitHub Repository Secrets Tanımlama
GitHub deposunda **Settings → Secrets and variables → Actions** altına aşağıdaki secret'ları ekleyin:

| Secret Adı | Açıklama |
| :--- | :--- |
| `AWS_ACCESS_KEY_ID` | Terraform AWS dağıtımı için IAM kullanıcı Access Key ID |
| `AWS_SECRET_ACCESS_KEY` | Terraform AWS dağıtımı için IAM kullanıcı Secret Access Key |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Hosting dağıtımı için GCP Service Account JSON içeriği |

### Adım 2: Terraform & GitHub Actions CI/CD Akışı
Proje altyapısı iki Terraform modülünden oluşur:
- `infra/aws/`: S3 uploads bucket, Secrets Manager, IAM role/policy, API & Event Processor Lambda (Python 3.12), HTTP API Gateway (`GET /files`, `POST /files`, CORS).
- `infra/gcp/`: Firestore güvenlik kuralları (`allow read, write: if false`).

**Yerel / PR Öncesi Plan Kontrolü:**
```bash
cd infra/aws
terraform init
terraform plan
```

**Otomatik Dağıtım (`main` dalına merge / push veya `workflow_dispatch`):**
`.github/workflows/deploy.yml` iş akışı iki sıralı job çalıştırır:
1. **`terraform-aws`:**
   - AWS kimlik doğrulaması (`aws sts get-caller-identity`).
   - Python 3.12 ortamında `backend/api/requirements.txt` bağımlılıklarını AL2023 uyumlu Linux wheel'ları (`manylinux_2_28_x86_64`, `manylinux2014_x86_64`) ile paketleme.
   - `terraform init`, `terraform apply -auto-approve` ve `terraform output` (`api_endpoint`, `secret_arn`, `uploads_bucket`).
2. **`deploy-frontend`** (`needs: terraform-aws`):
   - `frontend/` dizininden `firebase-tools` CLI ile Firebase Hosting'e canlı dağıtım (`https://zulal-multicloud-app.web.app`).

### Adım 3: AWS Secrets Manager Konfigürasyonu
Terraform çalıştıktan sonra oluşan `zulal-multicloud-gallery-secrets` sırrına `ENTRA_CLIENT_ID` ve `FIREBASE_SERVICE_ACCOUNT_JSON` değerlerini AWS CloudShell üzerinden ekleyin:

```bash
export ENTRA_CLIENT_ID="<ENTRA_CLIENT_ID>"
export FIREBASE_SA_FILE="firebase-sa.json"

SECRET_PAYLOAD=$(python3 -c '
import json, os
with open(os.environ["FIREBASE_SA_FILE"]) as f:
    fb = json.load(f)
print(json.dumps({
    "ENTRA_CLIENT_ID": os.environ["ENTRA_CLIENT_ID"],
    "FIREBASE_SERVICE_ACCOUNT_JSON": fb
}))
')

aws secretsmanager put-secret-value \
  --region eu-north-1 \
  --secret-id "zulal-multicloud-gallery-secrets" \
  --secret-string "$SECRET_PAYLOAD"
```

### Adım 4: Frontend ve Microsoft Entra ID Ayarları
1. `frontend/index.html` dosyasında `ENTRA_CLIENT_ID` ve `API_BASE_URL` (Terraform çıktısındaki `api_endpoint`) değerlerinin güncel olduğundan emin olun ve `main` dalına pushlayın.
2. **Microsoft Entra Admin Center → App registrations → Authentication → Single-page application (SPA)** altına şu Redirect URI'ları ekleyin:
   - `https://zulal-multicloud-app.web.app`
   - `https://zulal-multicloud-app.firebaseapp.com`

---

## 5. Maliyet Tahmini (Cost Estimate)

Aşağıdaki tablo, düşük trafikli bir öğrenci/demo senaryosuna (aylık ~1.000 API isteği, ~100 dosya yükleme, <1 GB depolama) göre tahmini aylık maliyetleri özetler:

| Servis | Sağlayıcı | Ücretsiz Kullanım Kotası (Free Tier) | Tahmini Kullanım | Tahmini Aylık Maliyet (USD) |
| :--- | :--- | :--- | :--- | :--- |
| **AWS Lambda** (API + Processor) | AWS | Aylık 1M istek & 400.000 GB-sn (Always Free) | ~1.100 istek / <500 GB-sn | **$0.00** |
| **AWS API Gateway (HTTP API)** | AWS | İlk 12 ay 1M istek/ay (sonrası $1.00 / 1M istek) | ~1.000 istek | **$0.00** |
| **Amazon S3** (Uploads + TF State) | AWS | İlk 12 ay 5 GB (sonrası $0.023 / GB) | <0.5 GB | **$0.00 – 0.02** |
| **AWS Secrets Manager** | AWS | 30 gün ücretsiz deneme, sonrası $0.40 / secret / ay | 1 secret (~100 API çağrısı) | **$0.40** *(deneme sonrası)* |
| **AWS CloudWatch Logs** | AWS | Aylık 5 GB veri alımı & 5 GB arşiv (Always Free) | <50 MB | **$0.00** |
| **Firebase Hosting** | GCP / Firebase | 10 GB depolama, 360 MB/gün transfer (Spark Plan) | <50 MB transfer | **$0.00** |
| **Cloud Firestore** | GCP / Firebase | Günlük 50K okuma, 20K yazma, 1 GiB depolama | <500 okuma/yazma | **$0.00** |
| **Google Analytics 4** | Google | Standart sürüm ücretsiz | Demo trafiği | **$0.00** |
| **Microsoft Entra ID** | Microsoft | Free Tier (App Registration & OIDC) | Test kullanıcıları | **$0.00** |
| **TOPLAM TAHMİNİ MALİYET** | **Multi-Cloud** | — | — | **~$0.00 – 0.42 / ay** |

### Actual Cost Screenshots

> Aşağıdaki alanlar, projenin gerçek AWS ve GCP fatura / maliyet ekran görüntüleri eklendikten sonra güncellenecektir.

#### AWS Billing & Cost Management
![AWS Actual Cost Screenshot](docs/images/aws-cost-placeholder.png)
*(Yer tutucu: AWS Billing Dashboard ekran görüntüsünü `docs/images/aws-cost-placeholder.png` konumuna ekleyip bu bölümü güncelleyin.)*

#### Google Cloud / Firebase Billing
![GCP Actual Cost Screenshot](docs/images/gcp-cost-placeholder.png)
*(Yer tutucu: GCP Billing / Firebase Spark Usage ekran görüntüsünü `docs/images/gcp-cost-placeholder.png` konumuna ekleyip bu bölümü güncelleyin.)*

---

## 6. Katkı Payı (Member Contribution)

| Üye | Rol & Sorumluluklar | Katkı Oranı |
| :--- | :--- | :--- |
| **Zülal Bozyel** | Uçtan uca çoklu bulut mimarisi tasarımı, Terraform IaC (`infra/aws`, `infra/gcp`), Python AWS Lambda API ve S3 Event Processor geliştirme, Firebase Hosting SPA frontend & Microsoft Entra ID (MSAL.js) entegrasyonu, AWS Secrets Manager & Firestore yapılandırması, GitHub Actions CI/CD pipeline kurulumu, CORS/SigV4 hata giderme ve canlı uçtan uca (E2E) testler. | **%100** |

---

## 7. Demo Video

- **Demo Video Bağlantısı:** `[Demo Video Linki Buraya Eklenecek](https://...)`
  - *(Videoda gösterilecek akış: Canlı uygulamaya erişim → Microsoft Entra ID ile giriş → Fotoğraf yükleme → S3 + Firestore + Event Processor Lambda doğrulaması → Bölgesel S3 Presigned URL ile fotoğraf görüntüleme → GA4 `upload_file` eventi.)*
