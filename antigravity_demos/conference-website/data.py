CONFERENCE_INFO = {
    "title": "Google Cloud Technologies Summit 2026",
    "theme": "Powering Next-Gen Enterprise with Gemini & Serverless",
    "date": "August 15, 2026",
    "location": "Google Cloud Campus, Sunnyvale, CA / Hybrid",
    "timezone": "PDT (Pacific Daylight Time)",
    "countdown_iso": "2026-08-15T09:00:00-07:00",  # August 15, 2026, 9:00 AM PDT (UTC-7)
}

CATEGORIES = {
    1: "AI & Data Analytics",
    2: "Cloud Infrastructure & Serverless"
}

EVENTS = [
    {
        "type": "break",
        "id": "welcome",
        "title": "Registration & Welcome Coffee",
        "start_time": "08:30 AM",
        "end_time": "09:00 AM",
        "duration": 30,
        "description": "Check-in at the registration desk, collect your badge, and enjoy morning coffee with fellow cloud pioneers.",
    },
    {
        "type": "talk",
        "id": "talk-1",
        "title": "Next-Gen AI: Unleashing Gemini Models on Vertex AI",
        "category_id": 1,
        "category_name": "AI & Data Analytics",
        "start_time": "09:00 AM",
        "end_time": "09:45 AM",
        "description": "Dive deep into Google Cloud's Vertex AI platform. Learn how to deploy, fine-tune, and orchestrate the latest Gemini multi-modal models for highly autonomous enterprise agentic workflows.",
        "speakers": [
            {
                "first_name": "Amit",
                "last_name": "Patel",
                "role": "Lead AI Research Scientist",
                "company": "Google Cloud",
                "linkedin_url": "https://www.linkedin.com/in/amit-patel-ai-gcp"
            },
            {
                "first_name": "Jordan",
                "last_name": "Smith",
                "role": "Principal MLOps Engineer",
                "company": "Vertex AI Platform",
                "linkedin_url": "https://www.linkedin.com/in/jordan-smith-mlops"
            }
        ]
    },
    {
        "type": "talk",
        "id": "talk-2",
        "title": "Serverless Scale: Architecting with Cloud Run and Eventarc",
        "category_id": 2,
        "category_name": "Cloud Infrastructure & Serverless",
        "start_time": "09:45 AM",
        "end_time": "10:30 AM",
        "description": "Learn how to build highly responsive, event-driven microservices using Cloud Run. We will cover automated zero-scaling, serverless container security, and Eventarc pub/sub routing configurations.",
        "speakers": [
            {
                "first_name": "Chloe",
                "last_name": "Dubois",
                "role": "Senior Cloud Solutions Architect",
                "company": "GCP Serverless Team",
                "linkedin_url": "https://www.linkedin.com/in/chloe-dubois-serverless"
            }
        ]
    },
    {
        "type": "break",
        "id": "coffee-1",
        "title": "Morning Coffee & Networking Break",
        "start_time": "10:30 AM",
        "end_time": "10:45 AM",
        "duration": 15,
        "description": "Stretch your legs, discuss the morning sessions, and enjoy freshly brewed local coffees with colleagues.",
    },
    {
        "type": "talk",
        "id": "talk-3",
        "title": "Real-time Streaming Analytics at Petabyte Scale with Dataflow",
        "category_id": 1,
        "category_name": "AI & Data Analytics",
        "start_time": "10:45 AM",
        "end_time": "11:30 AM",
        "description": "An deep-dive exploration of streaming architectures using Google Cloud Dataflow. Discover how to process real-time telemetry pipelines with unified batch-stream processing models, minimal lag, and high cost-efficiency.",
        "speakers": [
            {
                "first_name": "David",
                "last_name": "Miller",
                "role": "Staff Data Engineer",
                "company": "Waymo",
                "linkedin_url": "https://www.linkedin.com/in/david-miller-data"
            },
            {
                "first_name": "Priya",
                "last_name": "Sharma",
                "role": "Big Data Consultant",
                "company": "Google Cloud Professional Services",
                "linkedin_url": "https://www.linkedin.com/in/priya-sharma-gcp"
            }
        ]
    },
    {
        "type": "talk",
        "id": "talk-4",
        "title": "Zero Trust Security in Google Cloud: BeyondCorp & VPC Controls",
        "category_id": 2,
        "category_name": "Cloud Infrastructure & Serverless",
        "start_time": "11:30 AM",
        "end_time": "12:15 PM",
        "description": "Protect your cloud workloads without network perimeter limits. This session covers Identity-Aware Proxy (IAP) access control, VPC Service Controls architectures, and granular cryptographic auditing.",
        "speakers": [
            {
                "first_name": "Liam",
                "last_name": "O'Connor",
                "role": "Director of Cloud Security",
                "company": "SecureSphere Inc.",
                "linkedin_url": "https://www.linkedin.com/in/liam-oconnor-cloud-security"
            }
        ]
    },
    {
        "type": "talk",
        "id": "talk-5",
        "title": "Kubernetes Refined: Mastering GKE Autopilot for Production",
        "category_id": 2,
        "category_name": "Cloud Infrastructure & Serverless",
        "start_time": "12:15 PM",
        "end_time": "01:00 PM",
        "description": "Focus on the code, not the cluster. We will demonstrate how GKE Autopilot manages automated node pooling, regional auto-scaling, default security baselines, and performance optimization.",
        "speakers": [
            {
                "first_name": "Keiko",
                "last_name": "Tanaka",
                "role": "Principal Container Engineer",
                "company": "GKE Core Team",
                "linkedin_url": "https://www.linkedin.com/in/keiko-tanaka-kubernetes"
            },
            {
                "first_name": "Marcus",
                "last_name": "Chen",
                "role": "Site Reliability Lead",
                "company": "Google Cloud",
                "linkedin_url": "https://www.linkedin.com/in/marcus-chen-sre"
            }
        ]
    },
    {
        "type": "break",
        "id": "lunch",
        "title": "Conference Buffet Lunch (60 Minutes)",
        "start_time": "01:00 PM",
        "end_time": "02:00 PM",
        "duration": 60,
        "description": "Unwind and enjoy a complimentary organic buffet lunch at the main dining pavilion. Ideal for deep networking and socializing.",
    },
    {
        "type": "talk",
        "id": "talk-6",
        "title": "The Future of Databasing: Multi-Region Spanner and Spanner Graph",
        "category_id": 1,
        "category_name": "AI & Data Analytics",
        "start_time": "02:00 PM",
        "end_time": "02:45 PM",
        "description": "Combine the rigidity of relational databases, global ACID consistency, and semantic graph models. Discover how Google Cloud's Spanner Graph enables lightning-fast fraud detection and knowledge graphs.",
        "speakers": [
            {
                "first_name": "Sarah",
                "last_name": "Jenkins",
                "role": "Database Product Manager",
                "company": "Google Cloud",
                "linkedin_url": "https://www.linkedin.com/in/sarah-jenkins-spanner"
            },
            {
                "first_name": "Elena",
                "last_name": "Rostova",
                "role": "Principal Database Architect",
                "company": "Fintech Global",
                "linkedin_url": "https://www.linkedin.com/in/elena-rostova-databases"
            }
        ]
    },
    {
        "type": "talk",
        "id": "talk-7",
        "title": "FinOps on GCP: Optimizing Cloud Spend with BigQuery and Looker",
        "category_id": 1,
        "category_name": "AI & Data Analytics",
        "start_time": "02:45 PM",
        "end_time": "03:30 PM",
        "description": "Establish structural cost visibility. Learn how to map detailed billing data in BigQuery using custom cost queries, and compile actionable, interactive cost optimization dashboards in Looker.",
        "speakers": [
            {
                "first_name": "David",
                "last_name": "Miller",
                "role": "Staff Data Engineer",
                "company": "Waymo",
                "linkedin_url": "https://www.linkedin.com/in/david-miller-data"
            }
        ]
    },
    {
        "type": "break",
        "id": "coffee-2",
        "title": "Afternoon Refreshment Break",
        "start_time": "03:30 PM",
        "end_time": "03:45 PM",
        "duration": 15,
        "description": "Recharge with freshly squeezed citrus juices, matcha teas, and healthy energy bites before the final tech sessions.",
    },
    {
        "type": "talk",
        "id": "talk-8",
        "title": "Securing Software Supply Chains on Google Cloud",
        "category_id": 2,
        "category_name": "Cloud Infrastructure & Serverless",
        "start_time": "03:45 PM",
        "end_time": "04:30 PM",
        "description": "Validate what you deploy. This session details how to configure Artifact Registry scanning, build secure software metadata, and employ Binary Authorization to stop unverified containers on GKE.",
        "speakers": [
            {
                "first_name": "Liam",
                "last_name": "O'Connor",
                "role": "Director of Cloud Security",
                "company": "SecureSphere Inc.",
                "linkedin_url": "https://www.linkedin.com/in/liam-oconnor-cloud-security"
            },
            {
                "first_name": "Priya",
                "last_name": "Sharma",
                "role": "Big Data Consultant",
                "company": "Google Cloud Professional Services",
                "linkedin_url": "https://www.linkedin.com/in/priya-sharma-gcp"
            }
        ]
    },
    {
        "type": "break",
        "id": "closing",
        "title": "Closing Remarks & Happy Hour",
        "start_time": "04:30 PM",
        "end_time": "05:30 PM",
        "duration": 60,
        "description": "Recap the day's highlights, participate in Q&A raffles, and mingle over mocktails, craft drinks, and delicious hors d'oeuvres.",
    }
]
