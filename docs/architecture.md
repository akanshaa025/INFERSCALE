# InferScale Architecture

```mermaid
flowchart TD
    A[API Client] -->|Chat Completion Request| B[FastAPI Gateway]

    B --> C[API Key Authentication]
    C --> D{Cache Enabled?}

    D -->|Cache Hit| E[Cached Streaming Response]
    D -->|Cache Miss| F[Worker Pool]

    F --> G[Health Monitoring]
    F --> H[Request Scheduler]

    H --> I[Worker 1]
    H --> J[Worker 2]
    H --> K[Worker 3]

    I --> L[Streaming Response]
    J --> L
    K --> L

    L --> B
    B --> M[Prometheus Metrics]
    B --> N[JSON Request Logs]
    B --> O[Response Headers]

    E --> B
    B --> A
