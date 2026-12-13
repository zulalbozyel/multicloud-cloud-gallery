# Multi-Cloud Serverless Gallery (AWS + GCP/Firebase + Microsoft Entra ID)

## Demo Video

- **[Demo Videosunu İzle (Max 10 Dk)](https://youtu.be/hZTTwlf2SWE)**
- **Canlı Uygulama (Live URL):** https://zulal-multicloud-app.web.app
- **GitHub Deposu:** https://github.com/zulalbozyel/multicloud-cloud-gallery

> **Multi-Cloud Serverless Gallery**, AWS, Google Cloud (Firebase) ve Microsoft Entra ID servislerini **Terraform (IaC)** ve **GitHub Actions CI/CD** ile birleştiren sunucusuz (serverless) bir dosya ve fotoğraf galerisi uygulamasıdır.

---

## Architecture Diagram

```mermaid
flowchart TD
    User["Kullanici (Tarayici)"]
    Firebase["Firebase Hosting + MSAL Entra ID (SPA Frontend)"]
    Entra["Microsoft Entra ID (OAuth2 / OIDC + JWKS)"]
    GA4["Google Analytics 4 (G-ZFDGP1YX0P)"]
    APIGW["AWS HTTP API Gateway (GET/POST /files + CORS)"]
    ApiLambda["AWS API Lambda (Python 3.12 / AL2023)"]
    Secrets["AWS Secrets Manager (ENTRA_CLIENT_ID + Firebase SA)"]
    S3["AWS S3 Private Bucket (eu-north-1 / uploads/)"]
    ProcLambda["AWS S3 Event Processor Lambda (Python 3.12)"]
    CW["AWS CloudWatch Logs"]
    Firestore["Google Cloud Firestore (files Koleksiyonu)"]

    User -->|"1. Uygulamayi ac"| Firebase
    Firebase -->|"2. MSAL.js giris (ID Token)"| Entra
    Firebase -->|"3. Sayfa & upload_file analitik eventi"| GA4
    Firebase -->|"4. GET / POST /files (Bearer JWT)"| APIGW
    APIGW -->|"AWS_PROXY v2.0"| ApiLambda
    ApiLambda -->|"RS256 JWT imza dogrulama"| Entra
    ApiLambda -->|"Gizli anahtarlari oku"| Secrets
    ApiLambda -->|"Dosya yukle & SigV4 Presigned URL uret"| S3
    ApiLambda -->|"Meta veri yaz & listele (Admin SDK)"| Firestore
    S3 -->|"s3:ObjectCreated (uploads/)"| ProcLambda
    ProcLambda -->|"processed=true etiketi ekle"| S3
    ProcLambda -->|"S3_OBJECT_PROCESSED JSON logu"| CW
    User -->|"5. Bolgesel Presigned URL ile goruntule"| S3
```

---

## Multi-Cloud Component Breakdown (Which Cloud & Why)

| Bileşen | Bulut Sağlayıcı & Servis | Görevi | Neden Bu Bulut / Servis Seçildi? |
| :--- | :--- | :--- | :--- |
| **API & Compute** | **AWS Lambda (Python 3.12 / AL2023)** | `backend/api` (JWT doğrulama, S3 yükleme, presigned URL, Firestore okuma/yazma) ve `backend/processor` (S3 olay işleme) | Sunucusuz, istek başına ödeme modeli, yüksek ücretsiz kota (Always Free) ve S3 olay tetikleyicisiyle yerleşik entegrasyon. |
| **API Routing & CORS** | **AWS HTTP API Gateway (v2)** | `GET /files` ve `POST /files` yönlendirme + yerleşik `OPTIONS` CORS preflight | REST API'ye göre daha düşük maliyet ve gecikme; açık route'lar sayesinde `OPTIONS` preflight isteklerini Lambda'yı uyandırmadan doğrudan `HTTP 204` ile yanıtlar. |
| **Nesne Depolama** | **AWS S3 Private Bucket (`eu-north-1`)** | Yüklenen dosya/fotoğrafların dışa kapalı saklanması (`uploads/` öneki) ve bölgesel SigV4 Presigned URL üretimi | %99.999999999 (11 dokuz) dayanıklılık, Public Access Block ile sıfır herkese açık erişim riski ve kısa ömürlü (300 sn) imzalı erişim bağlantıları. |
| **Gizli Anahtar Yönetimi** | **AWS Secrets Manager** | `ENTRA_CLIENT_ID` ve `FIREBASE_SERVICE_ACCOUNT_JSON` sırlarını güvenli saklama | Hassas bilgilerin git geçmişinden ve ortam değişkenlerinden tamamen izole edilmesi; IAM en az yetki (least privilege) ilkesiyle yalnızca API Lambda'nın okuyabilmesi. |
| **Veritabanı** | **Google Cloud Firestore** | Yüklenen dosyaların meta verilerini (`filename`, `s3_key`, `size_bytes`, `uploaded_by`, `uploaded_at`) saklama ve sıralama | Sunucusuz NoSQL doküman modeli, düşük gecikmeli sorgulama ve Production Mode kuralları (`allow read, write: if false`) ile yalnızca backend Admin SDK erişimine izin vermesi. |
| **Frontend & CDN** | **Google Firebase Hosting** | Statik SPA (`frontend/index.html`) yayını (`https://zulal-multicloud-app.web.app`) | Global CDN, otomatik ücretsiz SSL sertifikası ve GitHub Actions üzerinden `firebase-tools` ile saniyeler içinde sıfır kesintili dağıtım. |
| **Analitik** | **Google Analytics 4 (GA4)** | Sayfa görüntüleme ve `upload_file` özel kullanım olaylarının takibi (`G-ZFDGP1YX0P`) | Firebase ekosistemiyle doğrudan uyum ve ücretsiz özel event analitiği. |
| **Kimlik Doğrulama** | **Microsoft Entra ID** | SPA kullanıcı girişi (MSAL.js) ve RS256 OIDC ID Token üretimi | Kurumsal ve bireysel Microsoft hesaplarını destekleyen standart OIDC/OAuth2 sağlayıcısı; backend'de durumsuz (stateless) JWKS doğrulaması sağlar. |

---

## How to Deploy

### 1. Ön Koşullar (Prerequisites)
- **AWS Hesabı:** `eu-north-1` bölgesinde Terraform remote state için `zulal-tfstate-2026` S3 bucket'ı ve dağıtım için IAM kullanıcı erişim anahtarları.
- **GCP / Firebase Projesi:** `zulal-multicloud-app` projesi, Production Mode Firestore veritabanı (`(default)`) ve Firebase Admin SDK Service Account JSON anahtarı.
- **Microsoft Entra ID:** **Single-page application (SPA)** platformu altında kayıtlı uygulama (`App registration`).

### 2. GitHub Repository Secrets
GitHub deposunda **Settings → Secrets and variables → Actions** altına aşağıdaki secret'ları tanımlayın:

| Secret Adı | Açıklama |
| :--- | :--- |
| `AWS_ACCESS_KEY_ID` | Terraform AWS dağıtımı için IAM Access Key ID |
| `AWS_SECRET_ACCESS_KEY` | Terraform AWS dağıtımı için IAM Secret Access Key |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Hosting dağıtımı için GCP Service Account JSON içeriği |

### 3. AWS Secrets Manager Kurulumu
Terraform AWS altyapısını oluşturduktan sonra `zulal-multicloud-gallery-secrets` sırrını AWS CloudShell (`eu-north-1`) üzerinden güncelleyin:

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

### 4. Microsoft Entra ID SPA Redirect URI Ayarı
**Microsoft Entra Admin Center → App registrations → Authentication → Single-page application (SPA)** altına şu Redirect URI'ları ekleyin:
- `https://zulal-multicloud-app.web.app`
- `https://zulal-multicloud-app.firebaseapp.com`

### 5. Terraform IaC & GitHub Actions CI/CD Akışı (`PR Plan → Merge Deploy`)
Proje altyapısı `infra/aws/` (AWS S3, Secrets Manager, IAM, Lambda, HTTP API Gateway) ve `infra/gcp/` (Firestore kuralları) altında Terraform ile tanımlıdır.

- **Pull Request (`main` hedefine PR açıldığında):**
  `.github/workflows/deploy.yml` iş akışı `terraform-aws` job'ında AWS STS kimliğini doğrular, Python 3.12 AL2023 wheel'larını (`manylinux_2_28_x86_64`, `manylinux2014_x86_64`) paketler ve **`terraform init` + `terraform plan -no-color`** çalıştırarak altyapı değişikliklerini önizler (`apply` ve Firebase deploy çalışmaz).
- **Merge / Push to `main` (veya manuel `workflow_dispatch`):**
  1. **`terraform-aws`:** `terraform init` → `terraform apply -auto-approve` → `terraform output` (`api_endpoint`, `secret_arn`, `uploads_bucket`).
  2. **`deploy-frontend`:** `frontend/` dizininden `firebase-tools` CLI ile Firebase Hosting canlı dağıtımını (`https://zulal-multicloud-app.web.app`) tamamlar.

*(Yerel doğrulama için: `cd infra/aws && terraform init && terraform plan`)*

---

## Cost Estimate & Actual Cost

Düşük trafikli öğrenci/demo kullanımı varsayımıyla (aylık ~1.000 API isteği, ~100 dosya yükleme, <1 GB depolama) tahmini aylık maliyet tablosu:

| Servis | Sağlayıcı | Ücretsiz Kota (Free Tier) | Tahmini Kullanım | Tahmini Aylık Maliyet (USD) |
| :--- | :--- | :--- | :--- | :--- |
| **AWS Lambda** (API + Processor) | AWS | Aylık 1M istek & 400.000 GB-sn (Always Free) | ~1.100 istek / <500 GB-sn | **$0.00** |
| **AWS HTTP API Gateway** | AWS | İlk 12 ay 1M istek/ay (sonrası $1.00 / 1M) | ~1.000 istek | **$0.00** |
| **Amazon S3** (Uploads + TF State) | AWS | İlk 12 ay 5 GB (sonrası $0.023 / GB) | <0.5 GB | **$0.00 – 0.02** |
| **AWS Secrets Manager** | AWS | 30 gün ücretsiz deneme, sonrası $0.40 / secret / ay | 1 secret (~100 okuma) | **$0.40** *(deneme sonrası)* |
| **AWS CloudWatch Logs** | AWS | Aylık 5 GB veri alımı & 5 GB arşiv (Always Free) | <50 MB | **$0.00** |
| **Firebase Hosting** | GCP / Firebase | 10 GB depolama, 360 MB/gün transfer (Spark Plan) | <50 MB transfer | **$0.00** |
| **Cloud Firestore** | GCP / Firebase | Günlük 50K okuma, 20K yazma, 1 GiB depolama | <500 okuma/yazma | **$0.00** |
| **Google Analytics 4** | Google | Standart sürüm ücretsiz | Demo trafiği | **$0.00** |
| **Microsoft Entra ID** | Microsoft | Free Tier (App Registration & OIDC) | Test kullanıcıları | **$0.00** |
| **TOPLAM TAHMİNİ MALİYET** | **Multi-Cloud** | — | — | **~$0.00 – 0.42 / ay** |

### Actual Cost Screenshots

#### AWS Billing & Cost Management
![AWS Cost](docs/screenshots/aws-cost.png)

#### Google Cloud / Firebase Billing
![GCP Cost](docs/screenshots/gcp-cost.png)

---

## Member Contribution

| Üye | Rol & Sorumluluklar | Katkı Oranı |
| :--- | :--- | :--- |
| **Zülal Bozyel** | Uçtan uca multi-cloud mimari tasarımı, Terraform altyapı kodlaması (`infra/aws`, `infra/gcp`), Python Lambda API & S3 Event Processor geliştirme, Firebase Hosting / Microsoft Entra ID frontend entegrasyonu, GitHub Actions CI/CD (`PR plan → merge deploy`) kurulumu ve canlı E2E testler. | **%100** |
