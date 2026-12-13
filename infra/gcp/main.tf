terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket = "zulal-tfstate-2026"
    key    = "gcp/terraform.tfstate"
    region = "eu-north-1"
  }
}

provider "google" {
  project = "zulal-multicloud-app"
  region  = "us-central1"
}

# Firestore güvenlik kuralları (Sadece Admin SDK üzerinden Backend erişebilir)
resource "google_firebaserules_ruleset" "firestore" {
  project = "zulal-multicloud-app"
  source {
    files {
      name    = "firestore.rules"
      content = <<-RULES
        rules_version = '2';
        service cloud.firestore {
          match /databases/{database}/documents {
            match /{document=**} {
              allow read, write: if false;
            }
          }
        }
      RULES
    }
  }
}

resource "google_firebaserules_release" "firestore_release" {
  name         = "cloud.firestore"
  ruleset_name = google_firebaserules_ruleset.firestore.name
  project      = "zulal-multicloud-app"
}
