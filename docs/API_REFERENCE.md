# API Reference (Manual Augmentation)

This document is the manual API reference for the Social Distribution backend.
It complements any auto-generated docs by adding:
- when each endpoint should be used,
- how to use each endpoint,
- why it should or should not be used,
- multiple examples per endpoint,
- request/response JSON field dictionaries with type + example + purpose,
- pagination behavior and usage notes.

## Base URL and Conventions

- Base API prefix: `/api/`
- Content type (JSON endpoints): `application/json`
- Auth: Django session auth (logged-in user); image upload uses authenticated multipart form upload.
- Path IDs:
  - `author_id`: UUID of a local author.
  - `serial`: entry serial string (URL-safe segment).
  - `entry_serial`: serial string of the target entry.
  - `pk`: integer comment ID.
  - `id`: UUID follow-request ID.
  - `follower_id` / `following_fqid`: can be UUID **or** URL-encoded FQID.

## Common JSON Objects

### Author Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"author"` | Object discriminator. |
| `id` | string (URL) | `"https://example.com/api/authors/550e8400-e29b-41d4-a716-446655440000"` | Federated author identity (FQID). |
| `url` | string (URL) | same as `id` | Alias for compatibility. |
| `host` | string (URL) | `"https://example.com/api/"` | Origin API host. |
| `displayName` | string | `"Alice"` | Human-readable author name. |
| `description` | string | `"Backend developer"` | Optional profile bio text. |
| `github` | string (URL) | `"https://github.com/alice"` | Optional GitHub profile URL. |
| `profileImage` | string (URL) | `"https://example.com/media/pfp.png"` | Optional profile image URL. |
| `page` | string (URL) | `"https://example.com/authors/550e..."` | Browser-facing author page URL. |

### Author Summary Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"author"` | Object discriminator. |
| `id` | string (URL) | `"https://example.com/api/authors/550e..."` | Federated author identity. |
| `host` | string (URL) | `"https://example.com/api/"` | Origin host. |
| `displayName` | string | `"Alice"` | Display label. |
| `description` | string | `"Backend developer"` | Optional short bio. |
| `profileImage` | string (URL) | `"https://example.com/media/pfp.png"` | Optional avatar URL. |
| `page` | string (URL) | `"https://example.com/authors/550e..."` | Public profile page. |

### Entry (Post) Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"post"` | Object discriminator. |
| `id` | string (URL) | `"https://example.com/api/authors/{author_id}/posts/{serial}"` | Entry FQID. |
| `title` | string | `"Sprint update"` | Entry title. |
| `content` | string | `"Done with API docs."` | Entry body payload. |
| `contentType` | string | `"text/plain"` | MIME-like content format. |
| `author` | object (`AuthorSummary`) | `{ ... }` | Entry owner metadata. |
| `visibility` | enum string | `"PUBLIC"` | Audience control (`PUBLIC`, `UNLISTED`, `FRIENDS_ONLY`, `DELETED`). |
| `published` | string (datetime ISO 8601) | `"2026-03-01T10:15:30Z"` | Creation/publication timestamp. |

### Entry Write Body

| Field | Type | Example | Purpose |
|---|---|---|---|
| `title` | string | `"Sprint update"` | New/updated title. |
| `content` | string | `"Done with API docs."` | New/updated post body. |
| `contentType` | string | `"text/markdown"` | Optional write content type (`text/plain`, `text/markdown`, `image/jpeg`, `image/png`). |
| `visibility` | enum string | `"PUBLIC"` | Optional audience (`PUBLIC`, `UNLISTED`, `FRIENDS_ONLY`, `DELETED`). |

### Comment Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"comment"` | Object discriminator. |
| `id` | string (URL) | `"https://example.com/api/authors/{author_id}/commented/{uuidhex}"` | Comment FQID. |
| `author` | object (`AuthorSummary`) | `{ ... }` | Comment author metadata. |
| `post` | string (URL) | `"https://example.com/api/authors/{author_id}/posts/{serial}"` | Target post FQID. |
| `content` | string | `"Nice post."` | Comment text. |
| `contentType` | string | `"text/plain"` | Comment format. |
| `published` | string (datetime ISO 8601) | `"2026-03-01T10:20:00Z"` | Creation timestamp. |

### Comment Write Body

| Field | Type | Example | Purpose |
|---|---|---|---|
| `content` | string | `"Nice post."` | Comment text payload. |
| `contentType` | string | `"text/plain"` | Optional content format. |

### Like Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"like"` | Object discriminator. |
| `id` | string (URL) | `"https://example.com/api/authors/{author_id}/liked/{uuidhex}"` | Like FQID. |
| `author` | object (`AuthorSummary`) | `{ ... }` | User who liked. |
| `object` | string (URL) | `"https://example.com/api/authors/{owner_id}/posts/{serial}"` | Liked post FQID. |
| `published` | string (datetime ISO 8601) | `"2026-03-01T10:25:00Z"` | Like creation timestamp. |

### Follow Request Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"Follow"` | Object discriminator. |
| `id` | string (URL) | `"https://example.com/api/authors/{target_id}/followers/{actor_id}"` | Follow-request FQID. |
| `summary` | string | `"Alice wants to follow Bob"` | User-facing request summary. |
| `actor` | object (`AuthorSummary`) | `{ ... }` | Request sender. |
| `object` | object (`AuthorSummary`) | `{ ... }` | Request recipient. |
| `status` | enum string | `"PENDING"` | Request status (`PENDING`, `ACCEPTED`, `REJECTED`). |

### Hosted Image Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `id` | string (UUID) | `"550e8400-e29b-41d4-a716-446655440000"` | Image identifier. |
| `url` | string (URL) | `"https://example.com/media/uploads/images/pic.png"` | Public media URL. |
| `content_type` | string | `"image/png"` | Uploaded media MIME type. |
| `created_at` | string (datetime ISO 8601) | `"2026-03-01T10:40:00Z"` | Upload timestamp. |

### Common Error Object

| Field | Type | Example | Purpose |
|---|---|---|---|
| `detail` | string | `"Authentication required."` | Human-readable reason for failure. |

---

## Pagination

Pagination in this API is endpoint-specific (not globally uniform):

1. **Authors list (`GET /api/authors/`)**
   - Uses DRF `PageNumberPagination` internally.
   - Query params accepted: `page`, `size`.
   - Response body is custom (`{"type":"authors","authors":[...]}`) and does **not** expose standard `next/previous/count` fields.

2. **Likes, Comments, Liked lists**
   - Query params: `page` (default `1`), `size` (defaults vary by endpoint).
   - Response shape includes pagination metadata:
     - `page_number`, `size`, `count`, and `src`.

3. **Other list endpoints**
   - Return full arrays without explicit pagination metadata.

### Pagination Usage Example

- Request: `GET /api/authors/{author_id}/posts/{entry_serial}/comments/?page=2&size=3`
- Response fields:
  - `page_number`: current page,
  - `size`: requested page size,
  - `count`: total matching records,
  - `src`: list for current page.

---

## Endpoint Documentation

## 1) Authors

### 1.1 `GET /api/authors/`

**When to use**
- To browse/discover local authors.

**How to use**
- Optional query params: `page`, `size`.

**Why use / why not use**
- Use for author directory pages.
- Do not use when you already know a specific author ID (use detail endpoint).

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"authors"` | Collection discriminator. |
| `authors` | array of `Author` | `[{...}]` | Local author records. |

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/?page=1&size=10"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/"
```

### 1.2 `POST /api/authors/`

**When to use**
- Rarely in this project; local authors are usually created through user registration/admin workflow.

**How to use**
- Send `Author` fields JSON.

**Why use / why not use**
- Can be useful for admin/internal migration scripts.
- Should generally not be exposed as a public client operation in MVP.

**Request JSON fields**
- `Author` object fields that are writable by serializer mapping (`displayName`, `description`, `github`, `profileImage`, `host`).

**Response JSON fields**
- Returns full `Author` object.

**Examples**

- Example A (minimal)
```bash
curl -X POST "http://localhost:8000/api/authors/" \
  -H "Content-Type: application/json" \
  -d '{"displayName":"Alice"}'
```

- Example B (full)
```bash
curl -X POST "http://localhost:8000/api/authors/" \
  -H "Content-Type: application/json" \
  -d '{"displayName":"Alice","description":"Dev","github":"https://github.com/alice","profileImage":"https://example.com/pfp.png","host":"https://example.com/api/"}'
```

### 1.3 `GET /api/authors/{id}/`

**When to use**
- To fetch one author profile by UUID path ID.

**How to use**
- Path `id` is UUID.

**Why use / why not use**
- Use for profile pages and owner metadata fetches.
- Do not use list endpoint + client filtering for a single author.

**Response JSON fields**
- Full `Author` object.

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/550e8400-e29b-41d4-a716-446655440000/"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/"
```

### 1.4 `PUT /api/authors/{id}/` and `PATCH /api/authors/{id}/`

**When to use**
- Owner updates own profile.

**How to use**
- Must be authenticated as matching owner.
- `PUT` for full replacement, `PATCH` for partial updates.

**Why use / why not use**
- Use to keep profile data current.
- Do not use from a different user account (returns `403`).

**Request JSON fields**
- Writable `Author` fields (same as create).

**Response JSON fields**
- Updated `Author` object.

**Examples**

- Example A (`PATCH`)
```bash
curl -X PATCH "http://localhost:8000/api/authors/${AUTHOR_ID}/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"displayName":"Alice Updated"}'
```

- Example B (`PUT`)
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"displayName":"Alice","description":"Backend dev","github":"https://github.com/alice","profileImage":"https://example.com/pfp.png","host":"https://localhost:8000/api/"}'
```

### 1.5 `DELETE /api/authors/{id}/`

**When to use**
- Only for admin/testing cleanup (if enabled by router defaults).

**How to use**
- Auth + ownership/permissions depend on global DRF policy; no explicit custom guard in this view.

**Why use / why not use**
- Use cautiously in controlled environments.
- Should not be relied on for product behavior in this MVP.

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/550e8400-e29b-41d4-a716-446655440000/"
```

---

## 2) Posts (Entries)

### 2.1 `GET /api/authors/{author_id}/posts/`

**When to use**
- List posts for an author profile.

**How to use**
- Public callers see only `PUBLIC` posts.
- Owner sees own non-deleted posts.

**Why use / why not use**
- Use for profile feed rendering.
- Do not assume all visibilities are returned for non-owner.

**Response JSON fields**
- Array of `Entry` objects.

**Examples**

- Example A (public view)
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/"
```

- Example B (owner session)
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/" -b cookies.txt -c cookies.txt
```

### 2.2 `POST /api/authors/{author_id}/posts/`

**When to use**
- Create a new post for owner profile.

**How to use**
- Must be authenticated as matching owner.
- Send `Entry Write Body`.

**Why use / why not use**
- Use for new content creation.
- Do not submit for another user’s `author_id` (`403`).

**Request JSON fields**
- `title`, `content`, `contentType`, `visibility`.

**Response JSON fields**
- Created `Entry` object.

**Examples**

- Example A (plain text public)
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"title":"Hello","content":"Plain text post","contentType":"text/plain","visibility":"PUBLIC"}'
```

- Example B (markdown friends-only)
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"title":"Private update","content":"**Team notes**","contentType":"text/markdown","visibility":"FRIENDS_ONLY"}'
```

### 2.3 `GET /api/authors/{author_id}/posts/{serial}/`

**When to use**
- Fetch one post by serial.

**How to use**
- Returns `404` for deleted posts.
- `FRIENDS_ONLY` requires owner or mutual follow relationship.

**Why use / why not use**
- Use for post detail view.
- Do not use list endpoint + local filtering for a single post.

**Response JSON fields**
- `Entry` object.

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" -b cookies.txt -c cookies.txt
```

### 2.4 `PUT|PATCH /api/authors/{author_id}/posts/{serial}/`

**When to use**
- Owner edits existing non-deleted post.

**How to use**
- Authenticated owner only.
- `PUT` full body, `PATCH` partial body.

**Why use / why not use**
- Use for normal edit flow.
- Do not use on deleted entries (`400`).

**Request JSON fields**
- `Entry Write Body` fields.

**Response JSON fields**
- Updated `Entry` object.

**Examples**

- Example A (`PATCH`)
```bash
curl -X PATCH "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"title":"Retitled"}'
```

- Example B (`PUT`)
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"title":"Complete replace","content":"Replaced body","contentType":"text/plain","visibility":"UNLISTED"}'
```

### 2.5 `DELETE /api/authors/{author_id}/posts/{serial}/`

**When to use**
- Owner soft-deletes own post.

**How to use**
- Authenticated owner only.

**Why use / why not use**
- Use to hide content while preserving DB row (soft delete).
- Do not expect hard-delete semantics.

**Response JSON fields**
- No body (`204 No Content`).

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/"
```

---

## 3) Post Likes

### 3.1 `GET /api/authors/{author_id}/posts/{entry_serial}/likes/`

**When to use**
- List likes on a specific post.

**How to use**
- Optional query params: `page`, `size`.

**Why use / why not use**
- Use for like counters and like user lists.
- Do not assume default size is small (`size` defaults to `50` here).

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"likes"` | Collection type. |
| `page_number` | integer | `1` | Current page. |
| `size` | integer | `50` | Page size used. |
| `count` | integer | `17` | Total likes count. |
| `src` | array of `Like` | `[{...}]` | Current-page likes. |

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/?page=1&size=10"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/"
```

### 3.2 `POST /api/authors/{author_id}/posts/{entry_serial}/likes/`

**When to use**
- Current authenticated author likes a post.

**How to use**
- Auth required.
- Body is not required by current implementation.

**Why use / why not use**
- Use to create a like edge.
- Do not repeat like on same post by same author (`400 Already liked`).

**Request JSON fields**
- No request JSON body required.

**Response JSON fields**
- Created `Like` object.

**Examples**

- Example A
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/" -b cookies.txt -c cookies.txt
```

- Example B (unauthenticated error)
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/"
```

### 3.3 `DELETE /api/authors/{author_id}/posts/{entry_serial}/likes/`

**When to use**
- Current authenticated author removes their like from a post.

**How to use**
- Auth required.
- Deletes the caller’s own like relation.

**Why use / why not use**
- Use for unlike action.
- Do not expect deleting another user’s like.

**Response JSON fields**
- No body (`204`).

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/"
```

---

## 4) Comments

### 4.1 `GET /api/authors/{author_id}/posts/{entry_serial}/comments/`

**When to use**
- List non-deleted comments on a post.

**How to use**
- Query params: `page`, `size` (`size` defaults to `5`).

**Why use / why not use**
- Use for comment threads.
- Do not rely on this endpoint to return soft-deleted comments.

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"comments"` | Collection type. |
| `page_number` | integer | `1` | Current page. |
| `size` | integer | `5` | Page size used. |
| `count` | integer | `42` | Total active comments count. |
| `src` | array of `Comment` | `[{...}]` | Current page comments. |

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/?page=1&size=5"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/"
```

### 4.2 `POST /api/authors/{author_id}/posts/{entry_serial}/comments/`

**When to use**
- Authenticated author comments on a post.

**How to use**
- Auth required.
- Send `Comment Write Body`.

**Why use / why not use**
- Use for creating discussion content.
- Do not submit without an author profile (`400`).

**Request JSON fields**
- `content`, `contentType`.

**Response JSON fields**
- Created `Comment` object.

**Examples**

- Example A
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"content":"Great writeup","contentType":"text/plain"}'
```

- Example B
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"content":"**Nice**","contentType":"text/markdown"}'
```

### 4.3 `GET /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/`

**When to use**
- Fetch a single comment by ID.

**How to use**
- `pk` is integer comment ID.

**Why use / why not use**
- Use for direct permalink/comment detail retrieval.
- Do not use for deleted comments (returns `404`).

**Response JSON fields**
- `Comment` object.

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/123/"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/"
```

### 4.4 `PUT|PATCH /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/`

**When to use**
- Author edits their own comment.

**How to use**
- Auth required.
- Caller must own the comment.

**Why use / why not use**
- Use to correct comment content.
- Do not use for other user’s comments (`403`).

**Request JSON fields**
- `Comment Write Body` fields.

**Response JSON fields**
- Updated `Comment` object.

**Examples**

- Example A (`PATCH`)
```bash
curl -X PATCH "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"content":"Edited comment"}'
```

- Example B (`PUT`)
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/" \
  -H "Content-Type: application/json" \
  -b cookies.txt -c cookies.txt \
  -d '{"content":"Replacement comment","contentType":"text/plain"}'
```

### 4.5 `DELETE /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/`

**When to use**
- Owner soft-deletes own comment.

**How to use**
- Auth required; owner-only.

**Why use / why not use**
- Use to hide comment while retaining row.
- Do not expect hard-delete semantics.

**Response JSON fields**
- No body (`204`).

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/123/"
```

---

## 5) Followers

### 5.1 `GET /api/authors/{author_id}/followers/`

**When to use**
- List accepted followers of an author.

**How to use**
- No body.

**Why use / why not use**
- Use for relationship displays.
- Do not expect pending requests in this list.

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"followers"` | Collection type. |
| `followers` | array of `AuthorSummary` | `[{...}]` | Accepted follower authors. |

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/550e8400-e29b-41d4-a716-446655440000/followers/"
```

### 5.2 `GET /api/authors/{author_id}/followers/{follower_id}/`

**When to use**
- Check if a specific author is a follower.

**How to use**
- `follower_id` can be UUID or URL-encoded FQID.

**Why use / why not use**
- Use for boolean-like “is follower” checks via `200`/`404`.
- Do not use when full follower list already loaded.

**Response JSON fields**
- `Author` object for the follower when relationship exists.

**Examples**

- Example A (UUID)
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${FOLLOWER_ID}/"
```

- Example B (encoded FQID)
```bash
curl -G "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/https%3A%2F%2Fremote.example%2Fapi%2Fauthors%2Fabcd/"
```

### 5.3 `PUT /api/authors/{author_id}/followers/{follower_id}/`

**When to use**
- Owner accepts a pending follower request through follower endpoint.

**How to use**
- Authenticated owner only.
- `follower_id` identifies sender.

**Why use / why not use**
- Use for transition PENDING → ACCEPTED.
- Do not use if no pending request exists (`404`).

**Response JSON fields**
- `Author` object (accepted follower).

**Examples**

- Example A
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${FOLLOWER_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${ENCODED_FQID}/" -b cookies.txt -c cookies.txt
```

### 5.4 `DELETE /api/authors/{author_id}/followers/{follower_id}/`

**When to use**
- Owner removes follower relationship/request.

**How to use**
- Authenticated owner only.

**Why use / why not use**
- Use to revoke follower relation.
- Do not use for non-owner account (`403`).

**Response JSON fields**
- No body (`204`).

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${FOLLOWER_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${ENCODED_FQID}/" -b cookies.txt -c cookies.txt
```

---

## 6) Following

### 6.1 `GET /api/authors/{author_id}/following/`

**When to use**
- List authors this actor currently follows.

**How to use**
- No body.

**Why use / why not use**
- Use to render outgoing relationship lists.
- Do not assume pending relationships are included.

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"following"` | Collection type. |
| `following` | array of `AuthorSummary` | `[{...}]` | Accepted follow targets. |

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/following/"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/550e8400-e29b-41d4-a716-446655440000/following/"
```

### 6.2 `GET /api/authors/{author_id}/following/{following_fqid}/`

**When to use**
- Check if owner follows a specific target.

**How to use**
- Authenticated owner only.
- Target path supports UUID or URL-encoded FQID.

**Why use / why not use**
- Use for precise relationship checks.
- Do not use with non-owner context (`403`).

**Response JSON fields**
- `Author` object (target) if following exists.

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${TARGET_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${ENCODED_FQID}/" -b cookies.txt -c cookies.txt
```

### 6.3 `PUT /api/authors/{author_id}/following/{following_fqid}/`

**When to use**
- Send follow request from owner to target (or re-open rejected request).

**How to use**
- Authenticated owner only.

**Why use / why not use**
- Use for follow intent.
- Do not use to follow self (`400`) or duplicate accepted/pending (`400`).

**Request JSON fields**
- No request JSON body required.

**Response JSON fields**
- `FollowRequest` object.

**Examples**

- Example A
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${TARGET_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${ENCODED_FQID}/" -b cookies.txt -c cookies.txt
```

### 6.4 `DELETE /api/authors/{author_id}/following/{following_fqid}/`

**When to use**
- Unfollow/remove outgoing relationship.

**How to use**
- Authenticated owner only.

**Why use / why not use**
- Use for explicit unfollow action.
- Do not use if relationship does not exist (`404 Not following`).

**Response JSON fields**
- No body (`204`).

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${TARGET_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${ENCODED_FQID}/" -b cookies.txt -c cookies.txt
```

---

## 7) Follow Requests

### 7.1 `GET /api/authors/{author_id}/follow_requests/`

**When to use**
- Owner fetches incoming pending follow requests.

**How to use**
- Authenticated owner only.

**Why use / why not use**
- Use to populate “incoming requests” UI.
- Do not use as non-owner (`403`).

**Response JSON fields**
- Array of `FollowRequest` objects.

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/"
```

### 7.2 `POST /api/authors/{author_id}/follow_requests/`

**When to use**
- Authenticated actor sends follow request to target author.

**How to use**
- Auth required.
- `author_id` is target.

**Why use / why not use**
- Use for canonical request creation flow.
- Do not use to follow self or duplicate existing accepted/pending request.

**Request JSON fields**
- No request JSON body required by implementation.

**Response JSON fields**
- Created `FollowRequest` object.

**Examples**

- Example A
```bash
curl -X POST "http://localhost:8000/api/authors/${TARGET_AUTHOR_ID}/follow_requests/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X POST "http://localhost:8000/api/authors/${TARGET_AUTHOR_ID}/follow_requests/"
```

### 7.3 `GET /api/authors/{author_id}/follow_requests/{id}/`

**When to use**
- Fetch one follow request by UUID.

**How to use**
- Path `id` is follow-request UUID.

**Why use / why not use**
- Use for detail inspection/debugging.
- Do not use list endpoint + client filter when direct ID is available.

**Response JSON fields**
- `FollowRequest` object.

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/" -b cookies.txt -c cookies.txt
```

### 7.4 `DELETE /api/authors/{author_id}/follow_requests/{id}/`

**When to use**
- Actor or recipient deletes/cancels follow request.

**How to use**
- Auth required.

**Why use / why not use**
- Use for request cancellation/cleanup.
- Do not use from unrelated account (`403`).

**Response JSON fields**
- No body (`204`).

**Examples**

- Example A
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/"
```

### 7.5 `POST /api/authors/{author_id}/follow_requests/{id}/accept/`

**When to use**
- Recipient accepts pending request.

**How to use**
- Authenticated as request recipient.

**Why use / why not use**
- Use for explicit accept transition.
- Do not call for non-pending request (`400`).

**Request JSON fields**
- No request JSON body required.

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `detail` | string | `"Follow request accepted."` | Status message. |

**Examples**

- Example A
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/accept/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/accept/"
```

### 7.6 `POST /api/authors/{author_id}/follow_requests/{id}/reject/`

**When to use**
- Recipient rejects pending request.

**How to use**
- Authenticated as request recipient.

**Why use / why not use**
- Use for explicit reject transition.
- Do not call for non-pending request (`400`).

**Request JSON fields**
- No request JSON body required.

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `detail` | string | `"Follow request rejected."` | Status message. |

**Examples**

- Example A
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/reject/" -b cookies.txt -c cookies.txt
```

- Example B
```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/reject/"
```

---

## 8) Liked (Posts Liked by Author)

### 8.1 `GET /api/authors/{author_id}/liked/`

**When to use**
- Fetch the posts an author has liked.

**How to use**
- Optional query params: `page`, `size`.

**Why use / why not use**
- Use for “liked posts” history.
- Do not confuse with post-likes endpoint (`/posts/{serial}/likes/`), which lists likes on one post.

**Response JSON fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"likes"` | Collection type. |
| `page_number` | integer | `1` | Current page. |
| `size` | integer | `50` | Page size used. |
| `count` | integer | `8` | Total likes by author. |
| `src` | array of `Like` | `[{...}]` | Current page like records. |

**Examples**

- Example A
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/liked/?page=1&size=20"
```

- Example B
```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/liked/"
```

---

## 9) Hosted Images

### 9.1 `POST /api/images/`

**When to use**
- Upload image for use in CommonMark posts.

**How to use**
- Multipart/form-data request with `image` file field.
- Must be authenticated.
- Limits: file must be image MIME and <= 5MB.

**Why use / why not use**
- Use for local image hosting and markdown embedding.
- Do not use JSON body; this endpoint requires multipart upload.

**Request fields (multipart)**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `image` | file | `avatar.png` | Binary image payload to store. |

**Response JSON fields**
- `Hosted Image Object` fields: `id`, `url`, `content_type`, `created_at`.

**Examples**

- Example A
```bash
curl -X POST "http://localhost:8000/api/images/" \
  -b cookies.txt -c cookies.txt \
  -F "image=@/path/to/picture.png"
```

- Example B (invalid content type)
```bash
curl -X POST "http://localhost:8000/api/images/" \
  -b cookies.txt -c cookies.txt \
  -F "image=@/path/to/file.txt"
```

---

## Interesting Behaviors and Integration Notes

1. Soft-delete behavior:
   - Entries and comments are soft-deleted; clients should treat `404` and missing list items as hidden/deleted states.

2. Relationship IDs in path:
   - `followers/{follower_id}` and `following/{following_fqid}` can accept UUID or URL-encoded FQID, which helps federation-ready identity checks.

3. Ownership enforcement:
   - Most mutating endpoints enforce owner identity in view logic and return `403` on impersonation attempts.

4. Follow-request dual APIs:
   - Similar behavior exists in both `/follow_requests/` and `/followers|following/` endpoints; choose one convention per client to reduce complexity.

5. Pagination inconsistency:
   - Some list endpoints use explicit pagination metadata (`count`, `src`), while others return plain arrays or custom wrappers.
   - Client implementations should be endpoint-aware rather than assuming one universal list schema.

---

## Suggested Postman/Auto-Doc Augmentation Checklist

If you generate baseline docs automatically, manually add:

- At least 2 real request/response examples per endpoint (success + failure preferred).
- A field dictionary for every request/response body (type + example + purpose).
- Explicit auth requirements per endpoint.
- Explicit pagination behavior and query parameters per list endpoint.
- Endpoint-level “when/how/why/why not” notes (included above).
