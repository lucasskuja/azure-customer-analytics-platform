# Azure Functions

`event_ingress` accepts subscription or engagement webhooks, validates a minimal envelope, and stores the unchanged event in the raw container with correlation metadata. Authentication and provider-specific signature verification belong at the edge in production. The function intentionally avoids transformation and orchestration responsibilities.

