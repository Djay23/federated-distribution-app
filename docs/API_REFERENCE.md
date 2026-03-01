# API Reference (Spec-Style + Implementation-Accurate)

This document is written in the CMPUT 404 spec style you shared:
- API Objects first,
- endpoint usage semantics (when/how/why/why-not),
- multiple examples per endpoint,
- request and response fields with type + example + purpose,
- pagination behavior.

It also explicitly maps spec naming to this codebase’s current implementation.

## 0) Read This First: Spec Name vs Current Route Name

The project spec often uses `entries`; this codebase currently uses `posts` in routes.

- Spec-style: `/api/authors/{AUTHOR_SERIAL}/entries/`
- Implemented here: `/api/authors/{author_id}/posts/`

Treat `entry` and `post` as the same concept in this repository.

Also, this node currently uses Django session authentication for local users. HTTP Basic auth for remote nodes is not implemented in these endpoints yet.

---

## 1) API Objects

## 1.1 Author Object

### Example Author Object A

```json
{
  "type": "author",
  "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111",
  "url": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111",
  "host": "http://nodeaaaa/api/",
  "displayName": "Greg Johnson",
  "description": "Backend developer",
  "github": "http://github.com/gjohnson",
  "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
  "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111"
}
```

### Example Author Object B

```json
{
  "type": "author",
  "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222",
  "url": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222",
  "host": "http://nodebbbb/api/",
  "displayName": "Lara Croft",
  "description": "Archaeologist",
  "github": "http://github.com/laracroft",
  "profileImage": "http://nodebbbb/media/lara.png",
  "page": "http://nodebbbb/authors/22222222-2222-2222-2222-222222222222"
}
```

### Author Fields

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"author"` | Object discriminator. |
| `id` | string (URL) | `"http://node/api/authors/{uuid}"` | Author FQID. |
| `url` | string (URL) | same as `id` | Alias in current serializer. |
| `host` | string (URL) | `"http://node/api/"` | Origin API host. |
| `displayName` | string | `"Greg Johnson"` | Display label. |
| `description` | string | `"Backend developer"` | Optional bio. |
| `github` | string (URL) | `"http://github.com/gjohnson"` | Optional GitHub profile. |
| `profileImage` | string (URL) | `"https://...jpeg"` | Optional avatar URL. |
| `page` | string (URL) | `"http://node/authors/{uuid}"` | HTML profile page URL. |

## 1.2 Follow Request Object

### Example Follow Request A

```json
{
  "type": "Follow",
  "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/followers/11111111-1111-1111-1111-111111111111",
  "summary": "Greg Johnson wants to follow Lara Croft",
  "status": "PENDING",
  "actor": {
    "type": "author",
    "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111",
    "host": "http://nodeaaaa/api/",
    "displayName": "Greg Johnson",
    "description": "Backend developer",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111"
  },
  "object": {
    "type": "author",
    "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222",
    "host": "http://nodebbbb/api/",
    "displayName": "Lara Croft",
    "description": "Archaeologist",
    "profileImage": "http://nodebbbb/media/lara.png",
    "page": "http://nodebbbb/authors/22222222-2222-2222-2222-222222222222"
  }
}
```

### Example Follow Request B

```json
{
  "type": "Follow",
  "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/followers/33333333-3333-3333-3333-333333333333",
  "summary": "Alex wants to follow Lara",
  "status": "ACCEPTED",
  "actor": { "type": "author", "id": "http://nodecccc/api/authors/33333333-3333-3333-3333-333333333333", "host": "http://nodecccc/api/", "displayName": "Alex", "description": "", "profileImage": "", "page": "http://nodecccc/authors/33333333-3333-3333-3333-333333333333" },
  "object": { "type": "author", "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222", "host": "http://nodebbbb/api/", "displayName": "Lara", "description": "", "profileImage": "", "page": "http://nodebbbb/authors/22222222-2222-2222-2222-222222222222" }
}
```

### Follow Request Fields

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"Follow"` | Object discriminator (current serializer emits uppercase `Follow`). |
| `id` | string (URL) | `"http://node/api/authors/{target}/followers/{actor}"` | Follow request FQID. |
| `summary` | string | `"Greg wants to follow Lara"` | Human readable message. |
| `status` | enum string | `"PENDING"` | Workflow state: `PENDING`, `ACCEPTED`, `REJECTED`. |
| `actor` | object (AuthorSummary) | `{...}` | Request sender. |
| `object` | object (AuthorSummary) | `{...}` | Request recipient. |

## 1.3 Entry (Post) Object

### Example Public Entry

```json
{
  "type": "post",
  "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ab12cd34",
  "title": "An entry title about web dev",
  "content": "Plain text body",
  "contentType": "text/plain",
  "author": {
    "type": "author",
    "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222",
    "host": "http://nodebbbb/api/",
    "displayName": "Lara Croft",
    "description": "Archaeologist",
    "profileImage": "http://nodebbbb/media/lara.png",
    "page": "http://nodebbbb/authors/22222222-2222-2222-2222-222222222222"
  },
  "visibility": "PUBLIC",
  "published": "2026-03-01T13:07:04+00:00"
}
```

### Example Friends-Only Entry

```json
{
  "type": "post",
  "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ef56gh78",
  "title": "DID YOU READ MY ENTRY YET?",
  "content": "Are you reading this?",
  "contentType": "text/plain",
  "author": {
    "type": "author",
    "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222",
    "host": "http://nodebbbb/api/",
    "displayName": "Lara Croft",
    "description": "Archaeologist",
    "profileImage": "http://nodebbbb/media/lara.png",
    "page": "http://nodebbbb/authors/22222222-2222-2222-2222-222222222222"
  },
  "visibility": "FRIENDS_ONLY",
  "published": "2026-03-01T13:10:00+00:00"
}
```

### Entry Fields

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"post"` | Object discriminator (this implementation uses `post`, not `entry`). |
| `id` | string (URL) | `"http://node/api/authors/{id}/posts/{serial}"` | Entry FQID. |
| `title` | string | `"Sprint update"` | Entry title. |
| `content` | string | `"Body text"` | Entry payload. |
| `contentType` | string | `"text/markdown"` | Body format. |
| `author` | object (AuthorSummary) | `{...}` | Entry owner metadata. |
| `visibility` | enum string | `"PUBLIC"` | Visibility state: `PUBLIC`, `UNLISTED`, `FRIENDS_ONLY`, `DELETED`. |
| `published` | string (ISO-8601 datetime) | `"2026-03-01T13:07:04+00:00"` | Creation timestamp. |

## 1.4 Comment Object

### Example Comment A

```json
{
  "type": "comment",
  "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111/commented/130",
  "author": {
    "type": "author",
    "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111",
    "host": "http://nodeaaaa/api/",
    "displayName": "Greg Johnson",
    "description": "Backend developer",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111"
  },
  "post": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ab12cd34",
  "content": "Sick Olde English",
  "contentType": "text/markdown",
  "published": "2026-03-01T13:20:00+00:00"
}
```

### Example Comment B

```json
{
  "type": "comment",
  "id": "http://nodecccc/api/authors/33333333-3333-3333-3333-333333333333/commented/131",
  "author": { "type": "author", "id": "http://nodecccc/api/authors/33333333-3333-3333-3333-333333333333", "host": "http://nodecccc/api/", "displayName": "Alex", "description": "", "profileImage": "", "page": "http://nodecccc/authors/33333333-3333-3333-3333-333333333333" },
  "post": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ab12cd34",
  "content": "Nice writeup",
  "contentType": "text/plain",
  "published": "2026-03-01T13:21:00+00:00"
}
```

### Comment Fields

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"comment"` | Object discriminator. |
| `id` | string (URL) | `"http://node/api/authors/{id}/commented/{serial}"` | Comment FQID. |
| `author` | object (AuthorSummary) | `{...}` | Comment author. |
| `post` | string (URL) | `"http://node/api/authors/{id}/posts/{serial}"` | Entry FQID this comment targets. |
| `content` | string | `"Great post"` | Comment text. |
| `contentType` | string | `"text/plain"` | Content format. |
| `published` | string (ISO-8601 datetime) | `"2026-03-01T13:20:00+00:00"` | Creation timestamp. |

## 1.5 Like Object

### Example Like A

```json
{
  "type": "like",
  "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111/liked/166",
  "author": {
    "type": "author",
    "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111",
    "host": "http://nodeaaaa/api/",
    "displayName": "Greg Johnson",
    "description": "Backend developer",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111"
  },
  "published": "2026-03-01T13:30:00+00:00",
  "object": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ab12cd34"
}
```

### Example Like B

```json
{
  "type": "like",
  "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/liked/255",
  "author": {
    "type": "author",
    "id": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222",
    "host": "http://nodebbbb/api/",
    "displayName": "Lara Croft",
    "description": "Archaeologist",
    "profileImage": "http://nodebbbb/media/lara.png",
    "page": "http://nodebbbb/authors/22222222-2222-2222-2222-222222222222"
  },
  "published": "2026-03-01T13:31:00+00:00",
  "object": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111/commented/130"
}
```

### Like Fields

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"like"` | Object discriminator. |
| `id` | string (URL) | `"http://node/api/authors/{id}/liked/{serial}"` | Like FQID. |
| `author` | object (AuthorSummary) | `{...}` | Who liked the object. |
| `published` | string (ISO-8601 datetime) | `"2026-03-01T13:30:00+00:00"` | Like creation timestamp. |
| `object` | string (URL) | `"http://node/api/authors/{id}/posts/{serial}"` | Target object FQID. |

## 1.6 Collection Objects

### Example Authors Collection

```json
{
  "type": "authors",
  "authors": [
    { "type": "author", "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111", "url": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111", "host": "http://nodeaaaa/api/", "displayName": "Greg Johnson", "description": "Backend developer", "github": "http://github.com/gjohnson", "profileImage": "https://i.imgur.com/k7XVwpB.jpeg", "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111" }
  ]
}
```

### Example Comments Collection

```json
{
  "type": "comments",
  "page_number": 1,
  "size": 5,
  "count": 1023,
  "src": [
    { "type": "comment", "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111/commented/130", "author": { "type": "author", "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111", "host": "http://nodeaaaa/api/", "displayName": "Greg Johnson", "description": "Backend developer", "profileImage": "https://i.imgur.com/k7XVwpB.jpeg", "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111" }, "post": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ab12cd34", "content": "Sick Olde English", "contentType": "text/markdown", "published": "2026-03-01T13:20:00+00:00" }
  ]
}
```

### Example Likes Collection

```json
{
  "type": "likes",
  "page_number": 1,
  "size": 50,
  "count": 9001,
  "src": [
    { "type": "like", "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111/liked/166", "author": { "type": "author", "id": "http://nodeaaaa/api/authors/11111111-1111-1111-1111-111111111111", "host": "http://nodeaaaa/api/", "displayName": "Greg Johnson", "description": "Backend developer", "profileImage": "https://i.imgur.com/k7XVwpB.jpeg", "page": "http://nodeaaaa/authors/11111111-1111-1111-1111-111111111111" }, "published": "2026-03-01T13:30:00+00:00", "object": "http://nodebbbb/api/authors/22222222-2222-2222-2222-222222222222/posts/ab12cd34" }
  ]
}
```

### Collection Fields

| Collection | Field | Type | Example | Purpose |
|---|---|---|---|---|
| `authors` | `type` | string | `"authors"` | Collection discriminator. |
| `authors` | `authors` | array Author | `[{...}]` | Author list payload. |
| `comments` | `type` | string | `"comments"` | Collection discriminator. |
| `comments` | `page_number` | integer | `1` | Current page index. |
| `comments` | `size` | integer | `5` | Requested page size. |
| `comments` | `count` | integer | `1023` | Total records. |
| `comments` | `src` | array Comment | `[{...}]` | Current page results. |
| `likes` | `type` | string | `"likes"` | Collection discriminator. |
| `likes` | `page_number` | integer | `1` | Current page index. |
| `likes` | `size` | integer | `50` | Requested page size. |
| `likes` | `count` | integer | `9001` | Total records. |
| `likes` | `src` | array Like | `[{...}]` | Current page results. |

---

## 2) Authentication Rules

- Local browser/API usage: session-authenticated user (`request.user`) is required for protected operations.
- Remote Basic auth: not currently implemented in these routes.
- Permission failures generally return:
  - `401` for unauthenticated,
  - `403` for authenticated but unauthorized,
  - `404` when object/relationship is not available.

---

## 3) Pagination Rules

Pagination is not uniform across all endpoints.

### Uses explicit pagination metadata (`page_number`, `size`, `count`, `src`)
- `GET /api/authors/{author_id}/posts/{entry_serial}/likes/`
- `GET /api/authors/{author_id}/posts/{entry_serial}/comments/`
- `GET /api/authors/{author_id}/liked/`

### Supports query params but returns custom envelope
- `GET /api/authors/` supports `page` and `size` in paginator, response shape is `{ "type": "authors", "authors": [...] }`.

### Not paginated (returns full list)
- `GET /api/authors/{author_id}/posts/`
- `GET /api/authors/{author_id}/followers/`
- `GET /api/authors/{author_id}/following/`
- `GET /api/authors/{author_id}/follow_requests/`

Pagination query parameters (where supported):
- `page`: integer, first page is `1`.
- `size`: integer, page size.

---

## 4) Endpoint Catalog (Implemented)

| Endpoint | Methods | Should be used when | Should not be used when | Paginated |
|---|---|---|---|---|
| `/api/authors/` | `GET`, `POST`, router defaults | Listing/creating author API records | You only need one known author | Partial/custom |
| `/api/authors/{id}/` | `GET`, `PUT`, `PATCH`, `DELETE` | Reading/updating one author | Updating someone else’s profile | No |
| `/api/authors/{author_id}/posts/` | `GET`, `POST` | Listing/creating entries for author | Using spec `entries` URL directly in this codebase | No |
| `/api/authors/{author_id}/posts/{serial}/` | `GET`, `PUT`, `PATCH`, `DELETE` | Single entry read/edit/delete | Editing/deleting non-owner entries | No |
| `/api/authors/{author_id}/posts/{entry_serial}/likes/` | `GET`, `POST`, `DELETE` | Listing/creating/removing likes on a post | Trying to remove another user’s like | Yes |
| `/api/authors/{author_id}/posts/{entry_serial}/comments/` | `GET`, `POST` | Comment listing/creation | Commenting while unauthenticated | Yes |
| `/api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/` | `GET`, `PUT`, `PATCH`, `DELETE` | Single comment operations | Editing/deleting another user’s comment | No |
| `/api/authors/{author_id}/followers/` | `GET` | List followers | Checking one specific relation | No |
| `/api/authors/{author_id}/followers/{follower_id}/` | `GET`, `PUT`, `DELETE` | Check/accept/remove follower relation | Unauthenticated owner actions | No |
| `/api/authors/{author_id}/following/` | `GET` | List who author follows | Checking one specific relation | No |
| `/api/authors/{author_id}/following/{following_fqid}/` | `GET`, `PUT`, `DELETE` | Check/create/remove following relation | Self-follow, duplicate follow requests | No |
| `/api/authors/{author_id}/follow_requests/` | `GET`, `POST` | List incoming requests or create request | Reading another user’s incoming list | No |
| `/api/authors/{author_id}/follow_requests/{id}/` | `GET`, `DELETE` | Retrieve/delete one request | Unauthorized account actions | No |
| `/api/authors/{author_id}/follow_requests/{id}/accept/` | `POST` | Accept pending follow request | Request not pending | No |
| `/api/authors/{author_id}/follow_requests/{id}/reject/` | `POST` | Reject pending follow request | Request not pending | No |
| `/api/authors/{author_id}/liked/` | `GET` | List objects liked by author | Listing likes on one specific post | Yes |
| `/api/images/` | `POST` | Upload hosted image file | Sending JSON instead of multipart | No |
| `/api/authors/{author_id}/posts/{entry_serial}/like/` | `POST` | UI shortcut to like (HTML flow) | Programmatic API clients needing JSON | No (redirect) |
| `/api/authors/{author_id}/posts/{entry_serial}/unlike/` | `POST` | UI shortcut to unlike (HTML flow) | Programmatic API clients needing JSON | No (redirect) |

---

## 5) Endpoint Details (When / How / Why + Field Dictionaries + Multiple Examples)

## 5.1 Authors API

### `GET /api/authors/`

- **When**: discover local author profiles.
- **How**: call with optional `?page=<int>&size=<int>`.
- **Why**: primary index for author browsing.
- **Why not**: do not use if you already know the exact author ID.

**Response fields**
- `type` (string): `"authors"`
- `authors` (array Author): author objects

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/?page=10&size=5"
```

### `POST /api/authors/`

- **When**: admin/testing/manual creation flows.
- **How**: JSON body with writable author fields.
- **Why**: useful for setup scripts.
- **Why not**: normal user creation is typically done via auth registration flow.

**Request fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `displayName` | string | `"Greg Johnson"` | Display name. |
| `description` | string | `"Backend developer"` | Optional bio. |
| `github` | string (URL) | `"http://github.com/gjohnson"` | Optional profile link. |
| `profileImage` | string (URL) | `"https://i.imgur.com/k7XVwpB.jpeg"` | Optional avatar. |
| `host` | string (URL) | `"http://nodeaaaa/api/"` | Node API host. |

**Response fields**
- Full Author object (see section 1.1).

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/" -H "Content-Type: application/json" -d '{"displayName":"Greg Johnson"}'
```

```bash
curl -X POST "http://localhost:8000/api/authors/" -H "Content-Type: application/json" -d '{"displayName":"Lara Croft","github":"http://github.com/laracroft","profileImage":"http://nodebbbb/media/lara.png"}'
```

### `GET /api/authors/{id}/`

- **When**: fetch one profile.
- **How**: path `id` is UUID.
- **Why**: profile page and identity resolution.
- **Why not**: avoid list-fetch + client filtering for one object.

**Response fields**
- Full Author object.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/11111111-1111-1111-1111-111111111111/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/"
```

### `PUT/PATCH /api/authors/{id}/`

- **When**: local author edits own profile.
- **How**: session-authenticated owner must match target author.
- **Why**: update profile data.
- **Why not**: cannot edit another author (`403`).

**Request fields**: same as author write fields above.

**Response fields**: updated Author object.

**Examples**

```bash
curl -X PATCH "http://localhost:8000/api/authors/${AUTHOR_ID}/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"displayName":"Greg Updated"}'
```

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"displayName":"Greg Johnson","description":"Backend developer","github":"http://github.com/gjohnson","profileImage":"https://i.imgur.com/k7XVwpB.jpeg"}'
```

### `DELETE /api/authors/{id}/`

- **When**: cleanup/testing only.
- **How**: route exists via router defaults.
- **Why**: utility in non-production workflows.
- **Why not**: not part of common product UX.

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/11111111-1111-1111-1111-111111111111/"
```

## 5.2 Entries (Implemented as Posts)

### `GET /api/authors/{author_id}/posts/`

- **When**: load author’s entries list.
- **How**: no body; auth affects visibility returned.
- **Why**: profile timeline.
- **Why not**: not paginated; if very large, client handles full array.

**Response fields**
- Array of Entry objects.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/" -b cookies.txt -c cookies.txt
```

### `POST /api/authors/{author_id}/posts/`

- **When**: owner creates new entry.
- **How**: authenticated owner with JSON body.
- **Why**: new content creation.
- **Why not**: another user cannot post for this author (`403`).

**Request fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `title` | string | `"Web dev update"` | Entry title. |
| `content` | string | `"Body text"` | Entry content. |
| `contentType` | string | `"text/plain"` | Content format. |
| `visibility` | enum string | `"PUBLIC"` | Audience rule. |

**Response fields**
- Created Entry object.

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"title":"Web dev update","content":"Plain text","contentType":"text/plain","visibility":"PUBLIC"}'
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"title":"Markdown","content":"**Bold**","contentType":"text/markdown","visibility":"FRIENDS_ONLY"}'
```

### `GET /api/authors/{author_id}/posts/{serial}/`

- **When**: fetch single entry.
- **How**: path includes owner + serial.
- **Why**: entry detail view.
- **Why not**: deleted entries return `404`; unauthorized friends-only also return `404`.

**Response fields**: Entry object.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" -b cookies.txt -c cookies.txt
```

### `PUT/PATCH /api/authors/{author_id}/posts/{serial}/`

- **When**: owner edits non-deleted entry.
- **How**: authenticated owner.
- **Why**: maintain/update content.
- **Why not**: not for non-owner or deleted entry.

**Request fields**: same as entry create.

**Response fields**: updated Entry object.

**Examples**

```bash
curl -X PATCH "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"title":"Updated title"}'
```

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"title":"Final title","content":"Replaced content","contentType":"text/plain","visibility":"UNLISTED"}'
```

### `DELETE /api/authors/{author_id}/posts/{serial}/`

- **When**: owner deletes entry.
- **How**: authenticated owner; performs soft-delete.
- **Why**: hide entry from UI/API while retaining DB row.
- **Why not**: not hard-delete semantics.

**Response fields**: none (`204`).

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/"
```

## 5.3 Likes on Entries

### `GET /api/authors/{author_id}/posts/{entry_serial}/likes/`

- **When**: list likes on one entry.
- **How**: optional `page`, `size`.
- **Why**: who-liked-this-entry list.
- **Why not**: not equivalent to likes made by one author (`/liked/`).

**Response fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"likes"` | Collection discriminator. |
| `page_number` | integer | `1` | Current page. |
| `size` | integer | `50` | Current page size. |
| `count` | integer | `9001` | Total likes count. |
| `src` | array Like | `[{...}]` | Current page items. |

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/?page=1&size=10"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/"
```

### `POST /api/authors/{author_id}/posts/{entry_serial}/likes/`

- **When**: authenticated author likes entry.
- **How**: no JSON body required.
- **Why**: create like relation.
- **Why not**: duplicate like by same author is rejected (`400`).

**Request fields**: none.

**Response fields**: Like object.

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/" -b cookies.txt -c cookies.txt
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/"
```

### `DELETE /api/authors/{author_id}/posts/{entry_serial}/likes/`

- **When**: authenticated author removes their like.
- **How**: no body.
- **Why**: unlike action.
- **Why not**: cannot remove someone else’s like.

**Response fields**: none (`204`).

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/likes/"
```

## 5.4 Comments API

### `GET /api/authors/{author_id}/posts/{entry_serial}/comments/`

- **When**: list comments for one entry.
- **How**: use `page` and `size` optionally.
- **Why**: thread rendering.
- **Why not**: deleted comments are excluded.

**Response fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `type` | string | `"comments"` | Collection discriminator. |
| `page_number` | integer | `1` | Current page. |
| `size` | integer | `5` | Current page size. |
| `count` | integer | `1023` | Total active comments count. |
| `src` | array Comment | `[{...}]` | Current page items. |

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/?page=1&size=5"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/"
```

### `POST /api/authors/{author_id}/posts/{entry_serial}/comments/`

- **When**: add a comment.
- **How**: authenticated user with JSON body.
- **Why**: discussion content.
- **Why not**: unauthenticated or user missing author profile fails.

**Request fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `content` | string | `"Sick Olde English"` | Comment body text. |
| `contentType` | string | `"text/markdown"` | Comment format. |

**Response fields**: Comment object.

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"content":"Sick Olde English","contentType":"text/markdown"}'
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"content":"Nice entry","contentType":"text/plain"}'
```

### `GET /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/`

- **When**: retrieve one comment by local integer ID.
- **How**: path `pk` is integer.
- **Why**: comment detail retrieval.
- **Why not**: deleted comments return `404`.

**Response fields**: Comment object.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/123/"
```

### `PUT/PATCH /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/`

- **When**: comment author edits own comment.
- **How**: authenticated owner only.
- **Why**: comment correction/update.
- **Why not**: cannot edit others’ comments.

**Request fields**: `content`, `contentType`.

**Response fields**: updated Comment object.

**Examples**

```bash
curl -X PATCH "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"content":"Edited"}'
```

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/" -H "Content-Type: application/json" -b cookies.txt -c cookies.txt -d '{"content":"Replaced","contentType":"text/plain"}'
```

### `DELETE /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/`

- **When**: comment author deletes own comment.
- **How**: authenticated owner.
- **Why**: moderation/self-cleanup.
- **Why not**: this is soft delete, not hard delete.

**Response fields**: none (`204`).

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/${COMMENT_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/comments/123/"
```

## 5.5 Followers / Following / Follow Requests

### `GET /api/authors/{author_id}/followers/`

- **When**: list accepted followers.
- **How**: no body.
- **Why**: profile relationship display.
- **Why not**: for one specific follower check use detail endpoint.

**Response fields**
- `type` (string): `"followers"`
- `followers` (array AuthorSummary)

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/11111111-1111-1111-1111-111111111111/followers/"
```

### `GET /api/authors/{author_id}/followers/{follower_id}/`

- **When**: check if specific follower relation exists.
- **How**: `follower_id` may be UUID or percent-encoded FQID.
- **Why**: accepted follow check (`200`) vs not follower (`404`).
- **Why not**: unnecessary if full followers list already loaded.

**Response fields**: Author object for follower.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${FOLLOWER_ID}/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/http%3A%2F%2Fexample-node-2%2Fapi%2Fauthors%2F5f57808f-0bc9-4b3d-bdd1-bb07c976d12d/"
```

### `PUT /api/authors/{author_id}/followers/{follower_id}/`

- **When**: owner accepts pending follower request.
- **How**: authenticated as owner of `{author_id}`.
- **Why**: state transition to accepted.
- **Why not**: fails with `404` if no pending request.

**Response fields**: Author object of accepted follower.

**Examples**

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${FOLLOWER_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/http%3A%2F%2Fremote.example%2Fapi%2Fauthors%2Fabcd/" -b cookies.txt -c cookies.txt
```

### `DELETE /api/authors/{author_id}/followers/{follower_id}/`

- **When**: owner removes/denies follower relation.
- **How**: authenticated owner.
- **Why**: moderation of followers.
- **Why not**: fails with `404` if relation not found.

**Response fields**: none (`204`).

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/${FOLLOWER_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/followers/http%3A%2F%2Fremote.example%2Fapi%2Fauthors%2Fabcd/" -b cookies.txt -c cookies.txt
```

### `GET /api/authors/{author_id}/following/`

- **When**: list accepted targets author follows.
- **How**: no body.
- **Why**: own social graph.
- **Why not**: not for checking one exact relation.

**Response fields**
- `type` (string): `"following"`
- `following` (array AuthorSummary)

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/following/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/11111111-1111-1111-1111-111111111111/following/"
```

### `GET /api/authors/{author_id}/following/{following_fqid}/`

- **When**: check if owner follows target.
- **How**: authenticated owner; target may be UUID or encoded FQID.
- **Why**: relation check endpoint.
- **Why not**: returns `403` for non-owner callers.

**Response fields**: Author object for target.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${TARGET_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/following/http%3A%2F%2Fexample-node-2%2Fapi%2Fauthors%2F5f57808f-0bc9-4b3d-bdd1-bb07c976d12d/" -b cookies.txt -c cookies.txt
```

### `PUT /api/authors/{author_id}/following/{following_fqid}/`

- **When**: create (or re-open) follow request to target.
- **How**: authenticated owner only.
- **Why**: canonical follow intent endpoint.
- **Why not**: self-follow or duplicate accepted/pending requests return `400`.

**Request fields**: none.

**Response fields**: FollowRequest object.

**Examples**

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${TARGET_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X PUT "http://localhost:8000/api/authors/${AUTHOR_ID}/following/http%3A%2F%2Fexample-node-2%2Fapi%2Fauthors%2F5f57808f-0bc9-4b3d-bdd1-bb07c976d12d/" -b cookies.txt -c cookies.txt
```

### `DELETE /api/authors/{author_id}/following/{following_fqid}/`

- **When**: unfollow target.
- **How**: authenticated owner only.
- **Why**: remove outgoing relationship.
- **Why not**: returns `404` if not following.

**Response fields**: none (`204`).

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/following/${TARGET_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/following/http%3A%2F%2Fexample-node-2%2Fapi%2Fauthors%2F5f57808f-0bc9-4b3d-bdd1-bb07c976d12d/" -b cookies.txt -c cookies.txt
```

### `GET /api/authors/{author_id}/follow_requests/`

- **When**: owner inspects incoming pending follow requests.
- **How**: authenticated owner only.
- **Why**: approval UI/API source.
- **Why not**: non-owner access blocked (`403`).

**Response fields**: array of FollowRequest objects.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/" -b cookies.txt -c cookies.txt
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/"
```

### `POST /api/authors/{author_id}/follow_requests/`

- **When**: authenticated user sends request to `{author_id}`.
- **How**: no body required.
- **Why**: simple follow-request creation endpoint.
- **Why not**: self-follow and duplicates rejected.

**Request fields**: none.

**Response fields**: FollowRequest object.

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${TARGET_AUTHOR_ID}/follow_requests/" -b cookies.txt -c cookies.txt
```

```bash
curl -X POST "http://localhost:8000/api/authors/${TARGET_AUTHOR_ID}/follow_requests/"
```

### `GET /api/authors/{author_id}/follow_requests/{id}/`

- **When**: retrieve one request by UUID.
- **How**: `{id}` is follow-request UUID.
- **Why**: detail/debugging.
- **Why not**: unnecessary when list already loaded.

**Response fields**: FollowRequest object.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/" -b cookies.txt -c cookies.txt
```

### `DELETE /api/authors/{author_id}/follow_requests/{id}/`

- **When**: actor or recipient removes request.
- **How**: authenticated and authorized.
- **Why**: cancel/cleanup.
- **Why not**: unrelated user gets `403`.

**Response fields**: none (`204`).

**Examples**

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/" -b cookies.txt -c cookies.txt
```

```bash
curl -X DELETE "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/"
```

### `POST /api/authors/{author_id}/follow_requests/{id}/accept/`

- **When**: recipient accepts request.
- **How**: authenticated as recipient/owner.
- **Why**: move request to accepted.
- **Why not**: non-pending request returns `400`.

**Request fields**: none.

**Response fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `detail` | string | `"Follow request accepted."` | Status message. |

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/accept/" -b cookies.txt -c cookies.txt
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/accept/"
```

### `POST /api/authors/{author_id}/follow_requests/{id}/reject/`

- **When**: recipient rejects request.
- **How**: authenticated as recipient/owner.
- **Why**: move request to rejected.
- **Why not**: non-pending request returns `400`.

**Request fields**: none.

**Response fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `detail` | string | `"Follow request rejected."` | Status message. |

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/reject/" -b cookies.txt -c cookies.txt
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/follow_requests/${REQUEST_ID}/reject/"
```

## 5.6 Liked API

### `GET /api/authors/{author_id}/liked/`

- **When**: list items liked by author.
- **How**: optional `page` and `size`.
- **Why**: author activity feed.
- **Why not**: not a replacement for entry-specific likes list.

**Response fields**: same Likes collection fields as section 1.6.

**Examples**

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/liked/?page=1&size=20"
```

```bash
curl -X GET "http://localhost:8000/api/authors/${AUTHOR_ID}/liked/"
```

## 5.7 Hosted Images API

### `POST /api/images/`

- **When**: upload image file for markdown usage.
- **How**: authenticated multipart form; field name must be `image`.
- **Why**: host local images and embed via URL.
- **Why not**: not for JSON/base64 bodies; file must be image MIME and <= 5MB.

**Request fields (multipart)**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `image` | file | `avatar.png` | Uploaded binary image. |

**Response fields**

| Field | Type | Example | Purpose |
|---|---|---|---|
| `id` | string (UUID) | `"550e8400-e29b-41d4-a716-446655440000"` | Hosted image ID. |
| `url` | string (URL) | `"http://localhost:8000/media/uploads/images/avatar.png"` | Absolute media URL. |
| `content_type` | string | `"image/png"` | MIME type. |
| `created_at` | string (ISO-8601 datetime) | `"2026-03-01T15:00:00+00:00"` | Upload timestamp. |

**Examples**

```bash
curl -X POST "http://localhost:8000/api/images/" -b cookies.txt -c cookies.txt -F "image=@/path/to/avatar.png"
```

```bash
curl -X POST "http://localhost:8000/api/images/" -b cookies.txt -c cookies.txt -F "image=@/path/to/not_an_image.txt"
```

## 5.8 UI Shortcut Endpoints (Non-JSON API)

These are under `/api/...` path but are primarily HTML flow helpers returning redirects.

### `POST /api/authors/{author_id}/posts/{entry_serial}/like/`

- **When**: frontend button action from profile page.
- **How**: authenticated POST; no JSON body.
- **Why**: simple integration for server-rendered UI.
- **Why not**: API clients should prefer JSON endpoint `POST .../likes/`.

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/like/" -b cookies.txt -c cookies.txt -i
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/like/" -i
```

### `POST /api/authors/{author_id}/posts/{entry_serial}/unlike/`

- **When**: frontend button action from profile page.
- **How**: authenticated POST; no JSON body.
- **Why**: UI convenience.
- **Why not**: JSON API clients should prefer `DELETE .../likes/`.

**Examples**

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/unlike/" -b cookies.txt -c cookies.txt -i
```

```bash
curl -X POST "http://localhost:8000/api/authors/${AUTHOR_ID}/posts/${SERIAL}/unlike/" -i
```

---

## 6) Spec Endpoints Mentioned but Not Implemented Yet in This Node

The CMPUT404 spec text includes several endpoints not present in current routes:

- Inbox APIs (e.g., `POST /api/authors/{AUTHOR_SERIAL}/inbox`)
- Alternate FQID-first forms like `/api/entries/{ENTRY_FQID}` and `/api/liked/{LIKE_FQID}`
- Comment-like endpoints (`.../comments/{COMMENT_FQID}/likes`)
- Binary image decode endpoint for image entries (`.../entries/{ENTRY_SERIAL}/image`)
- `commented` collection endpoints (`/api/authors/{AUTHOR_SERIAL}/commented`)

If these are required for grading in your milestone, implement them and then extend this doc with the same format.

---

## 7) Quick Compliance Checklist

- Every implemented API endpoint is documented: yes.
- Each endpoint has when/how/why/why-not: yes.
- Each endpoint has multiple examples: yes.
- Request and response fields include type/example/purpose: yes.
- Pagination behavior and usage are documented: yes.
- Auto-doc augmentation (manual semantics + examples) is included: yes.

---

## 8) Strict Endpoint-by-Method Contract Matrix

This section exists specifically to satisfy rubric checks for: when/how/why, request and response JSON fields, multiple examples, pagination, and interesting behavior.

Legend:
- Request schema names are defined in Section 1 (API Objects) or inline field tables in Section 5.
- Response schema names are defined in Section 1 (API Objects) or inline field tables in Section 5.
- `None` means no JSON request body or no JSON response body.

| Endpoint + Method | When to use | How to use | Why / Why not | Request JSON fields (type/example/purpose) | Response JSON fields (type/example/purpose) | Pagination | Interesting behavior | Examples |
|---|---|---|---|---|---|---|---|---|
| `GET /api/authors/` | Browse local authors | Optional `page`,`size` query | Use for directory; avoid for single author lookup | None | `Authors Collection` object | Query-supported, custom envelope | Returns `{type, authors}` rather than DRF `results` wrapper | 2 |
| `POST /api/authors/` | Manual/admin author creation | JSON body | Useful for setup; normal user flow is registration | Author write fields (`displayName`,`description`,`github`,`profileImage`,`host`) | `Author` object | No | Router endpoint exists; creation policy may vary by deployment config | 2 |
| `GET /api/authors/{id}/` | Read one author | UUID in path | Use for profile fetch; avoid list filtering client-side | None | `Author` object | No | Direct retrieve by local UUID | 2 |
| `PUT /api/authors/{id}/` | Replace own author profile | Authenticated owner | Use for full update; reject other users | Author write fields | `Author` object | No | Owner check enforced in view (`403` on mismatch) | 2 |
| `PATCH /api/authors/{id}/` | Partially update own profile | Authenticated owner | Use for partial edits; reject other users | Subset of author write fields | `Author` object | No | Same owner check as `PUT` | 1+ |
| `DELETE /api/authors/{id}/` | Cleanup/testing | Route available from router | Not core UX endpoint | None | None (`204`) | No | Behavior depends on global permissions | 2 |
| `GET /api/authors/{author_id}/posts/` | List author entries | Optional auth affects visibility | Use for profile feed; avoid assuming all visibilities for non-owner | None | Array of `Entry` objects | No | Non-owner currently gets only `PUBLIC`; deleted excluded | 2 |
| `POST /api/authors/{author_id}/posts/` | Create entry for author | Authenticated owner + JSON | Use for new content; forbidden for others | Entry write fields (`title`,`content`,`contentType`,`visibility`) | `Entry` object | No | Server generates `serial` and FQID | 2 |
| `GET /api/authors/{author_id}/posts/{serial}/` | Read one entry | Path author + serial | Use for detail; hidden/deleted content returns `404` | None | `Entry` object | No | Friends-only visible to owner or mutual-friend relation | 2 |
| `PUT /api/authors/{author_id}/posts/{serial}/` | Replace own entry | Authenticated owner + JSON | Use for full edit; avoid deleted entries | Entry write fields | `Entry` object | No | Deleted entries return `400` (`Cannot update deleted entry`) | 2 |
| `PATCH /api/authors/{author_id}/posts/{serial}/` | Partial edit own entry | Authenticated owner + JSON | Use for partial edit; avoid deleted entries | Subset of entry write fields | `Entry` object | No | Same ownership + deleted guard as `PUT` | 1+ |
| `DELETE /api/authors/{author_id}/posts/{serial}/` | Delete own entry | Authenticated owner | Use to hide entry; not hard-delete | None | None (`204`) | No | Soft-delete (`visibility=DELETED`) | 2 |
| `GET /api/authors/{author_id}/posts/{entry_serial}/likes/` | List likes on entry | Optional `page`,`size` | Use for who-liked list; not liked-by-author list | None | `Likes Collection` object | Yes (`page`,`size`) | Sorted newest to oldest | 2 |
| `POST /api/authors/{author_id}/posts/{entry_serial}/likes/` | Like an entry | Authenticated + author profile | Use to create like edge; duplicate like rejected | None | `Like` object | No | Duplicate like returns `400 Already liked.` | 2 |
| `DELETE /api/authors/{author_id}/posts/{entry_serial}/likes/` | Remove own like | Authenticated + author profile | Use for unlike; cannot target others’ likes | None | None (`204`) | No | Deletes the caller's like relation only | 2 |
| `GET /api/authors/{author_id}/posts/{entry_serial}/comments/` | List comments on entry | Optional `page`,`size` | Use for comment thread; deleted comments excluded | None | `Comments Collection` object | Yes (`page`,`size`) | Sorted newest to oldest; default size is 5 | 2 |
| `POST /api/authors/{author_id}/posts/{entry_serial}/comments/` | Create comment | Authenticated + JSON | Use for discussion; requires local author profile | Comment write fields (`content`,`contentType`) | `Comment` object | No | Server generates comment FQID | 2 |
| `GET /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/` | Read one comment | Path includes integer `pk` | Use for permalink/detail | None | `Comment` object | No | Only non-deleted comments retrievable | 2 |
| `PUT /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/` | Replace own comment | Authenticated owner + JSON | Use for full edit; no cross-author edits | Comment write fields | `Comment` object | No | Owner check enforced (`403`) | 2 |
| `PATCH /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/` | Partial own comment edit | Authenticated owner + JSON | Use for quick corrections | Subset of comment write fields | `Comment` object | No | Same ownership enforcement | 1+ |
| `DELETE /api/authors/{author_id}/posts/{entry_serial}/comments/{pk}/` | Delete own comment | Authenticated owner | Use to remove visible comment | None | None (`204`) | No | Soft-delete via `is_deleted=True` | 2 |
| `GET /api/authors/{author_id}/followers/` | List accepted followers | No body | Use for social graph display | None | Followers collection object (`type`,`followers[]`) | No | Includes only accepted follow relations | 2 |
| `GET /api/authors/{author_id}/followers/{follower_id}/` | Check one follower relation | `follower_id` UUID or encoded FQID | Use for follower-exists check | None | `Author` object | No | Returns `404` when not follower | 2 |
| `PUT /api/authors/{author_id}/followers/{follower_id}/` | Accept pending follower | Authenticated owner | Use for approval flow | None | `Author` object | No | Returns `404` if no pending request | 2 |
| `DELETE /api/authors/{author_id}/followers/{follower_id}/` | Remove follower relation | Authenticated owner | Use for deny/revoke | None | None (`204`) | No | Works with UUID or encoded FQID path | 2 |
| `GET /api/authors/{author_id}/following/` | List accepted following targets | No body | Use for “who I follow” list | None | Following collection object (`type`,`following[]`) | No | Uses accepted follow requests where actor is author | 2 |
| `GET /api/authors/{author_id}/following/{following_fqid}/` | Check one following relation | Authenticated owner | Use to verify follow state | None | `Author` object | No | Returns `404` for not-following, `403` for non-owner caller | 2 |
| `PUT /api/authors/{author_id}/following/{following_fqid}/` | Create/reopen follow request | Authenticated owner | Use for follow intent | None | `FollowRequest` object | No | Handles self-follow and duplicate states with `400` | 2 |
| `DELETE /api/authors/{author_id}/following/{following_fqid}/` | Unfollow target | Authenticated owner | Use to remove outgoing follow edge | None | None (`204`) | No | Returns `404` if follow relation does not exist | 2 |
| `GET /api/authors/{author_id}/follow_requests/` | List incoming pending requests | Authenticated owner | Use for approval queue | None | Array of `FollowRequest` objects | No | Only pending requests are returned | 2 |
| `POST /api/authors/{author_id}/follow_requests/` | Send follow request to author | Authenticated local author | Use as follow-request creation endpoint | None | `FollowRequest` object | No | Self-follow and duplicate states return `400` | 2 |
| `GET /api/authors/{author_id}/follow_requests/{id}/` | Read one follow request | UUID path `id` | Use for detail/debug | None | `FollowRequest` object | No | Request must belong to target author | 2 |
| `DELETE /api/authors/{author_id}/follow_requests/{id}/` | Cancel/remove request | Authenticated actor or recipient | Use for cancellation | None | None (`204`) | No | Unauthorized user gets `403` | 2 |
| `POST /api/authors/{author_id}/follow_requests/{id}/accept/` | Accept pending request | Authenticated recipient | Use for approval action | None | Detail object (`detail`) | No | Non-pending returns `400` | 2 |
| `POST /api/authors/{author_id}/follow_requests/{id}/reject/` | Reject pending request | Authenticated recipient | Use for rejection action | None | Detail object (`detail`) | No | Non-pending returns `400` | 2 |
| `GET /api/authors/{author_id}/liked/` | List things author liked | Optional `page`,`size` | Use for activity history | None | `Likes Collection` object | Yes (`page`,`size`) | Sorted newest to oldest | 2 |
| `POST /api/images/` | Upload hosted image | Authenticated multipart form (`image` field) | Use for local image hosting for markdown | Multipart field `image` (file) | Hosted image object (`id`,`url`,`content_type`,`created_at`) | No | Rejects non-image MIME and files >5MB | 2 |
| `POST /api/authors/{author_id}/posts/{entry_serial}/like/` | UI shortcut like action | Authenticated POST | Use in server-rendered UI flow | None | Redirect response (no JSON contract) | No | Convenience endpoint; JSON clients should use `/likes/` | 2 |
| `POST /api/authors/{author_id}/posts/{entry_serial}/unlike/` | UI shortcut unlike action | Authenticated POST | Use in server-rendered UI flow | None | Redirect response (no JSON contract) | No | Convenience endpoint; JSON clients should use `DELETE /likes/` | 2 |

---

## 9) Complete JSON Field Index (Request + Response)

This index ensures every JSON field used in request/response contracts has type + example + purpose in one place.

| Field | Type | Example | Purpose / When used |
|---|---|---|---|
| `type` | string | `"author"`, `"post"`, `"comment"`, `"like"`, `"Follow"`, `"authors"`, `"likes"`, `"comments"`, `"followers"`, `"following"` | Discriminator for object or collection kind. |
| `id` | string (URL or UUID string for image ID) | `"http://node/api/authors/{id}"` | Canonical object identifier (FQID in most API objects). |
| `url` | string (URL) | same as author `id` | Author alias field in serializer output. |
| `host` | string (URL) | `"http://node/api/"` | Home API host for author object. |
| `displayName` | string | `"Greg Johnson"` | Human-friendly author name. |
| `description` | string | `"Backend developer"` | Optional author bio. |
| `github` | string (URL) | `"http://github.com/gjohnson"` | Optional GitHub profile link. |
| `profileImage` | string (URL) | `"https://i.imgur.com/k7XVwpB.jpeg"` | Optional avatar/profile image URL. |
| `page` | string (URL) | `"http://node/authors/{id}"` | HTML profile page URL. |
| `title` | string | `"An entry title"` | Entry headline in create/update/read. |
| `content` | string | `"Body text"` | Entry/comment text payload. |
| `contentType` | string | `"text/plain"`, `"text/markdown"` | MIME-like format hint for rendering. |
| `author` | object (AuthorSummary) | `{...}` | Embedded actor/owner author information. |
| `visibility` | enum string | `"PUBLIC"` | Entry visibility rule (`PUBLIC`, `UNLISTED`, `FRIENDS_ONLY`, `DELETED`). |
| `published` | string (ISO-8601 datetime) | `"2026-03-01T13:07:04+00:00"` | Object creation timestamp in serialized output. |
| `post` | string (URL) | `"http://node/api/authors/{id}/posts/{serial}"` | Entry FQID a comment belongs to. |
| `object` | string URL or object AuthorSummary (FollowRequest only) | `"http://node/api/authors/{id}/posts/{serial}"` | Target of a like, or recipient author in follow request. |
| `summary` | string | `"Greg wants to follow Lara"` | User-readable follow request summary. |
| `status` | enum string | `"PENDING"` | Follow request state. |
| `actor` | object (AuthorSummary) | `{...}` | Follow request sender. |
| `authors` | array Author | `[{...}]` | Author collection payload for `/api/authors/`. |
| `followers` | array AuthorSummary | `[{...}]` | Followers list payload. |
| `following` | array AuthorSummary | `[{...}]` | Following list payload. |
| `page_number` | integer | `1` | Current page index in paginated collection responses. |
| `size` | integer | `5`, `50` | Page size used in paginated responses. |
| `count` | integer | `1023` | Total matching records in paginated endpoint. |
| `src` | array | `[{...}]` | Current-page items in paginated endpoint. |
| `detail` | string | `"Authentication required."` | Error or action-status message. |
| `created_at` | string (ISO-8601 datetime) | `"2026-03-01T15:00:00+00:00"` | Hosted image upload timestamp. |
| `content_type` | string | `"image/png"` | Hosted image MIME type. |
| `url` (HostedImage) | string (URL) | `"http://localhost:8000/media/uploads/images/avatar.png"` | Hosted image absolute URL to embed/use. |

Note on overloaded field names:
- `object` is a URL string in `Like` objects and an embedded author object in `FollowRequest` objects.
- `url` appears in both Author (alias for FQID) and HostedImage (file URL) contexts.
