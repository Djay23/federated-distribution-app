# 🍋 Lime — Distributed Social Network

A federated social network platform built for CMPUT 404 (Web Architecture) at the University of Alberta. Lime allows users across **independently hosted nodes** to connect, follow, and share posts with each other — similar to how Mastodon works, but built from scratch.

Think Twitter + Facebook, except different instances of the app can communicate across servers. A user on Node A can follow, send posts to, and receive content from a user on Node B.

---

## 🧠 Core Concept

Most social networks are siloed — your Instagram followers can't see your Tweets. Lime solves this by implementing a **node-to-node communication protocol** where each deployed instance of the app is a node that can authenticate with and exchange data with other nodes. Users are not locked to one server.

---

## ⚙️ Tech Stack

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?style=flat-square&logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4479A1?style=flat-square&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=flat-square&logo=javascript&logoColor=black)

---

## 🔑 Key Features

- **Federated node architecture** — independent server instances communicate via authenticated API connections
- **Cross-node following** — users can follow and receive content from users on external nodes
- **Inbox system** — payloads (posts, likes, follow requests) are routed and delivered across nodes via inbox endpoints
- **Follow request workflow** — send, receive, accept, and reject follow requests across local and remote nodes
- **Node authentication** — HTTP Basic Auth between nodes with CSP enforcement to restrict unauthorized connections
- **Node management UI** — admin interface for connecting to external nodes, managing credentials, and monitoring connections

---

## 📄 API Documentation

Full endpoint documentation including request/response fields, pagination behavior, and usage examples:

👉 [View API Reference](https://github.com/Djay23/federated-distribution-app/blob/main/docs/API_REFERENCE.md)

## 👨‍💻 My Contributions

**Backend & API**
- Built and connected API endpoints for **node-to-node communication**, including handshake authentication between servers
- Implemented **inbox endpoints** to handle sending and receiving of payloads (posts, likes, follow requests) across different nodes
- Developed **database models** for follow requests and inbox entries using Django ORM + PostgreSQL
- Enforced **Content Security Policy (CSP)** to restrict which nodes could communicate with the server

**Bug Fixing & Troubleshooting**
- Resolved critical issue where deleted entries were not registering as removed in the database
- Fixed follow request handling edge cases (duplicate requests, cross-node state mismatches)
- Debugged inbox delivery failures between nodes during inter-node integration testing
- Resolved Like and unlike payload mismatches and inbox delivery failures

**Testing**
- Wrote unit and integration tests for inbox endpoints and follow request flows
- Performed API endpoint testing across multiple deployed node instances to verify cross-node compatibility

**Frontend**
- Built the **node connection interface** — UI for admins to add external nodes, input credentials, and manage active connections

**DevOps** *(In Progress)*
- Containerizing the full application stack with **Docker Compose** for consistent multi-service deployment

---

## 🏗️ Architecture Overview

```
Node A (Lime Instance)          Node B (Lime Instance)
┌─────────────────────┐        ┌─────────────────────┐
│  Django Backend     │◄──────►│  Django Backend     │
│  PostgreSQL DB      │  HTTP  │  PostgreSQL DB      │
│  Inbox Endpoint     │  Auth  │  Inbox Endpoint     │
│  Follow API         │        │  Follow API         │
└─────────────────────┘        └─────────────────────┘
         ▲                               ▲
         │                               │
    User on Node A              User on Node B
    (can follow & interact with User on Node B)
```

---

## 👥 Team

- Oreva Adode
- Waylon Wang
- Tabrez Anwar
- Andy Zhou
- Aditi Padhi
- Will Thomas
