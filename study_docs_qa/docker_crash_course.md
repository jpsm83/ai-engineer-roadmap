# Docker Crash Course — Q&A

Fast-reference notes for TechWorld with Nana's *Docker Crash Course for Absolute Beginners* (YouTube).
**Why containers exist → kernel and virtual machines → clients → images and tags → run and ports → Dockerfile → development pipeline → data, Compose, and publish.**

---

## Part 1 — Why containers exist

### Development and deploy

**Question: What is Docker?**
**Docker** packages an application with its libraries and runtime into an **image**, then runs that image as a **container**: an isolated process with its own filesystem. The same image starts the same way on every machine that has a Docker engine.

**Question: What goes wrong when every developer installs services on the host?**
Each person installs Postgres, Redis, and the rest on their own OS, so the steps differ and two versions of one service fight over the same files and ports. A container ships one version inside the image, and another tag can run beside it because each container has its own filesystem.

**Question: How did a deploy work before containers, and what does an image change?**
Operations received an artifact plus a written install guide, and a missing step or a conflicting library version broke the server. With images, they install the Docker runtime once, then start the application image and one image per dependency. The configuration that used to live in the guide is in the image.

---

## Part 2 — Kernel and virtual machines

### What is virtualized

**Question: What are the two layers of an operating system?**
The **kernel** talks to hardware and hands out CPU, memory, and storage. The **applications layer** is everything that runs on that kernel.

**Question: What does a container virtualize, and what does a virtual machine virtualize?**
A container ships the applications layer and uses a Linux kernel it did not boot. A **virtual machine** ships the applications layer and its own kernel, so it is a full guest OS. Images are usually much smaller and start faster than VMs because a container does not boot a kernel.

**Question: How does Docker run a Linux image on Windows or macOS?**
A Linux applications layer needs a Linux kernel, so a Windows kernel cannot run it directly. **Docker Desktop** runs a Linux VM (on Windows the default backend is WSL 2) and the containers use that kernel. On a Linux host, Docker Engine (`docker-ce`) uses the host kernel, while Docker Desktop for Linux still runs a VM, so install the engine when you only need the CLI.

---

## Part 3 — Clients

### Engine, CLI, and UI

**Question: What do you install?**
Follow the current install page. Docker Desktop includes the **engine**, the CLI, Buildx, Compose, and a GUI, with separate Mac installers for Apple silicon and Intel. On a Linux server, install Engine from Docker's package repository (`docker-ce`, the CLI, containerd, Buildx, and the Compose plugin); the convenience script is for a test machine, not production.

**Question: How do you know the engine is ready?**
`docker version` prints a client section and a server section. `docker run hello-world` downloads a test image and prints a confirmation. Commands fail with a daemon error when the engine is stopped. `docker images` lists local images and `docker ps` lists running containers.

**Question: When do you use the GUI instead of the CLI?**
The Desktop UI lists images and containers and can start, stop, and delete them. It drives the same engine as the CLI. The commands in this file are the ones a terminal and CI use.

---

## Part 4 — Images, registries, and tags

### Image, container, and name

**Question: What is an image, and what is a container?**
An **image** is a read-only package: the applications layer, the runtime, files, and environment the process needs. A **container** is a running instance of that image. One image can start many containers. Stopping a container does not delete the image.

**Question: Which commands take an image, and which take a container?**
`docker pull`, `docker build`, `docker images`, and `docker rmi` take an image. `docker run` creates a container from an image. `docker ps`, `docker logs`, `docker stop`, `docker start`, and `docker rm` take a container id or name.

**Question: How do a registry, a repository, and a tag differ?**
A **registry** stores images. **Docker Hub** is the default, so `nginx` means Hub unless you name another host. A **repository** is one application in that registry, and a **tag** is a label on one build. `nginx:1.30` is repository `nginx`, tag `1.30`. A private name looks like `registry.example.com/team/node-app:1.0`.

**Question: What is a Docker Official Image, and when is a registry private?**
A **Docker Official Image** is curated with the upstream project. Prefer it to an unreviewed image of the same software. Use a private repository when the image is your application. Hub can host private repositories. A company registry is where CI pushes and servers pull.

**Question: What happens if you omit the tag, and what should you run instead?**
Docker uses the tag `latest`. It is only a label, and a later pull can change what it points at. Run a specific tag, such as `nginx:1.30` (the current stable line) or `postgres:19`, not `latest` and not a retired tag such as the course's `nginx:1.23`.

**Question: When do you pin an image by digest?**
A **digest** (`name:tag@sha256:…`) names one immutable build, so a rebuild of the tag cannot change the base. A digest does not pick up security fixes by itself, so bump the pin when you rebuild, and scan the image. Docker Scout is the scanner the Docker docs describe.

---

## Part 5 — Pull, run, ports, and lifecycle

### Pull, run, and ports

**Question: How do you download an image and start a container?**
`docker pull name:tag` only downloads. `docker run` creates a new container, pulls the tag if it is missing, and runs in the foreground until Ctrl+C. It does not reuse an earlier container. Add `-d` for **detached** mode, which prints the id, and read output with `docker logs -f --tail 100`.

**Question: Why is a running container unreachable, and how do you publish a port?**
The process listens on Docker's network, so the host reaches it only with `-p host:container`. `docker run -d -p 9000:80 nginx:1.30` serves container port 80 at `http://localhost:9000`. Other containers use the container port. Only one process on the host can bind a given host port.

### Start, stop, and names

**Question: How do you name, stop, and start a container without creating a new one?**
`docker run -d --name web -p 9000:80 nginx:1.30` sets a unique name (stopped containers count; otherwise Docker picks a random one), and `docker ps -a` shows what `docker ps` hides. `docker stop` sends SIGTERM, then SIGKILL after 10 seconds on Linux or 30 on Windows. `docker start` runs that same container again, and `docker kill` skips the wait.

---

## Part 6 — Dockerfile

### Instructions

**Question: What is a Dockerfile, and which base image do you start from?**
A **Dockerfile** is the recipe for an image. Each instruction adds a layer, and `FROM` sets the **base image**. A Node app uses a current Node LTS tag such as `node:26-alpine` (**Alpine** is small and uses musl; if a native dependency fails, use `node:26-slim`; the course's `node:19-alpine` is end of life).

**Question: How do full, slim, Alpine, distroless, and scratch differ?**
A full language image includes the build tools. **Slim** drops the extra OS packages. Alpine is smaller and uses musl. **Distroless** keeps runtime files and has no shell. **`scratch`** is empty, so the final process must be a static binary, and anything else, such as CA certificates for HTTPS, has to be copied in.

**Question: What do `COPY`, `WORKDIR`, `RUN`, `CMD`, and `EXPOSE` do?**
`COPY` puts context files into the image. A trailing slash on the destination makes Docker treat it as a directory. `WORKDIR` sets the directory for later instructions, `RUN` executes at **build** time and saves a layer, and `CMD` is the process `docker run` starts. `EXPOSE` documents the container port and does not publish it, so you still pass `-p`.

**Question: Why does deleting a file in a later instruction not shrink the image?**
Layers are only added. A later `RUN rm` hides the file, but the bytes stay in the earlier layer. Delete the file in the same `RUN` that created it, or do not copy it.

**Question: Why is the start command the exec form of `CMD`?**
The shell form runs under a shell that does not forward signals, so the app is not PID 1 and `docker stop` waits out the grace period. Use `CMD ["node", "server.js"]`. A normal build warns about the shell form (`JSONArgsRecommended`), and `docker build --check` reports that warning and a secret-like `ARG` or `ENV` without building.

**Question: What does a minimal Node Dockerfile look like?**
Copy the lockfile before the source so `npm ci` stays cached when only code changes. `npm ci` installs the lockfile. `USER node` drops root after the install. The official Node image provides that user.

```dockerfile
FROM node:26-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY . .
USER node
EXPOSE 3000
CMD ["node", "server.js"]
```

**Question: How do you build and run that image?**
`docker build -t node-app:1.0 .` from the directory that contains the Dockerfile. `-t` sets `name:tag`. The final `.` is the **build context**, the files sent to the engine. Then `docker run -d --name node-app -p 3000:3000 node-app:1.0`. Arguments after the image name replace `CMD`.

**Question: What should stay out of the build context?**
A `.dockerignore` next to the Dockerfile. Ignore `node_modules`, `.git`, `.env`, and local build output. `COPY . .` otherwise sends secrets into the image and can copy a host `node_modules` built for the wrong OS. The context is uploaded before the first instruction.

### Layers, users, and stages

**Question: How should layers be ordered, and how do you install OS packages?**
Put what changes least first: `FROM`, dependency files, `RUN` the install, then `COPY` the source, so a source-only change reuses the install layer. On Debian, update, install with `--no-install-recommends`, and delete `/var/lib/apt/lists` in that same `RUN`.

**Question: What belongs in one container, and why run as non-root?**
One main process, so the web server and its database are two containers, and logs go to stdout so `docker logs` works. Root inside the container is a worse breakout if the app is compromised. Use a user the image already has, after the root `RUN`. On `scratch`, which has no user database, use a numeric id such as `USER 65532:65532`.

**Question: When do you use a multi-stage build?**
Use a second `FROM` when the build needs a compiler the running process does not, and `COPY --from` copies only the artifact into the published stage. A static binary can end on `scratch` (`CGO_ENABLED=0` is what makes a Go binary static). A Node app stays on a runtime image. Copy a CA bundle into `scratch` when the process calls HTTPS.

---

## Part 7 — Development lifecycle

### From laptop to a dev server

**Question: Where does Docker sit while you are coding, and what happens after you commit?**
Run dependencies as containers. The app can still run on the host. A commit starts CI, which builds an image, tags it with the commit id, and pushes it to a private repository. The next environment pulls that same image plus the public dependency images.

---

## Part 8 — Data, networks, and Compose

### Cleanup

**Question: How do you delete containers and images, and how do you look inside one?**
`docker rm` removes a stopped container, `docker rm -f` stops it first, and `docker rmi` removes an image nothing still references. `docker run --rm` deletes the container on exit, which is right for a one-off command and wrong for a database. `docker system prune` removes stopped containers, unused networks, and dangling images, and with `-a` unused images too, but it deletes volumes only with `--volumes`. `docker exec -it web sh` opens a shell (Alpine has `sh`, not `bash`) and leaves the container running.

### Data, config, and networks

**Question: Why does database data disappear, and how do you keep it?**
The container's writable layer is deleted with the container. A **named volume** keeps that directory, and removing the container does not remove the volume. For PostgreSQL 18 and newer, mount `/var/lib/postgresql`. Through PostgreSQL 17 the mount was `/var/lib/postgresql/data`, and that old path does not persist data on 18+.

```bash
docker run -d --name db -v pgdata:/var/lib/postgresql \
  -e POSTGRES_PASSWORD=example -p 5432:5432 postgres:19
```

The official image will not start unless `POSTGRES_PASSWORD` is set. The official MongoDB image stores data at `/data/db`.

**Question: How do you pass configuration, and how do you use a secret during the build?**
`-e KEY=value` or `--env-file .env` sets configuration at start, so it is not copied into the image. `ENV` is a non-secret default, and a value in `ENV` or `ARG` stays in the image history. A **secret mount** exists only for one `RUN`: `docker build --secret id=token,env=TOKEN` and `RUN --mount=type=secret,id=token`, which reads `/run/secrets/token`.

**Question: How do two containers find each other?**
Put them on a user-defined network. The container name is the DNS name, and the app uses the container port. The default bridge network does not resolve container names. **Compose** creates the network for you and uses the service name as the hostname.

**Question: What restart policy should a long-running container use?**
`--restart unless-stopped` starts it again after a crash or a daemon reboot, and leaves it stopped if you stopped it. `always` also restarts one you stopped, after the daemon restarts. `on-failure` restarts only on a non-zero exit. The default is `no`.

### Compose and publish

**Question: What problem does Compose solve?**
**Compose** is one file for the services, the network, the volumes, and the ports. The CLI is `docker compose` (a space). `docker-compose` with a hyphen is the old standalone binary. `docker compose up -d` builds and starts `compose.yaml`. `docker compose down` removes the containers and the network, and `docker compose down -v` also deletes named volumes.

```yaml
services:
  app:
    build: .
    ports:
      - "3000:3000"
    environment:
      DATABASE_URL: postgres://db:5432/app
    depends_on:
      db:
        condition: service_started
  db:
    image: postgres:19
    environment:
      POSTGRES_PASSWORD: example
    volumes:
      - pgdata:/var/lib/postgresql
volumes:
  pgdata:
```

`service_started`, and the short form that only lists the service name, wait until the dependency container has started, not until it accepts connections. Use `condition: service_healthy` with a healthcheck when the app must not start early. The app should still retry its first connection. The hostname is the service name, `db`.

**Question: How do you push an image, and how should CI tag it?**
`docker login`, tag the image with the full repository name, then `docker push` that tag. In CI, tag with the commit SHA so a rollback deploys a previous SHA. A floating tag such as `latest` may move too, but the deploy should pin the SHA, and the pipeline that built the image is what pushes it.

```bash
docker tag node-app:1.0 registry.example.com/team/node-app:1.0
docker push registry.example.com/team/node-app:1.0
```

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Image | Read-only package of the app, runtime, and files |
| Container | A running instance of an image |
| Layer | One Dockerfile instruction, cached and only added |
| Registry | Service that stores image repositories |
| Repository | One application's images inside a registry |
| Tag | A movable label on an image, `name:tag` |
| Digest | Immutable id of one image build |
| `latest` | The tag Docker uses when you omit one |
| Base image | The `FROM` image you add the app to |
| Build context | Directory sent to the engine, the final `docker build` argument |
| Publish | `-p host:container` maps a host port to a container port |
| Volume | Named storage that outlives the container |
| Engine | The daemon that builds images and runs containers |
| Docker Desktop | Engine, CLI, and GUI, with a Linux VM on Mac, Windows, and Desktop on Linux |
| Official image | An image curated with the upstream project |
| `CMD` | Process started on `docker run`; exec form so it is PID 1 |
| `RUN` | Command executed at build time and saved as a layer |
| `EXPOSE` | Documents the container port and does not publish it |
| `scratch` | Empty base image; the final stage contains only what you copy |
| Secret mount | Build secret visible to one `RUN` and absent from the image |
| Compose | One file that runs a set of containers on a shared network |

---

## Formulas

- **Run:** `docker run -d --name app -p 3000:3000 --restart unless-stopped name:tag`
- **Build:** `docker build -t name:tag .` and `docker build --check .`
- **Volume:** `-v name:/var/lib/postgresql` for PostgreSQL 18+
- **Compose:** `docker compose up -d` · `docker compose down -v`
- **Publish:** `docker tag name:tag host/namespace/name:tag` then `docker push` that name

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
