# Multi-Cloud Cloud Gallery (AWS + Google Cloud/Firebase)

Bu proje, AWS ve Google Cloud (Firebase) servislerini bir arada kullanan, Terraform (IaC) ile yönetilen ve GitHub Actions (OIDC) üzerinden otomatik dağıtılan sunucusuz bir bulut dosya galerisi uygulamasıdır.

## Kullanılan Bulut Servisleri
- Frontend: Firebase Hosting + Google Analytics 4 (G-ZFDGP1YX0P)
- Kimlik Doğrulama: Microsoft Entra ID (MSAL.js)
- Backend API: AWS API Gateway + AWS Lambda (Python)
- Nesne Depolama: Amazon S3 (Private Bucket)
- Olay Güdümlü Fonksiyon: AWS Lambda (S3 ObjectCreated tetiklemeli)
- Veritabanı: Google Cloud Firestore
- Gizli Anahtar Yönetimi: AWS Secrets Manager
