FROM golang:1.27.5-bookworm@sha256:d4287285014a0f2664e06158c254c19ac707abbdc2120e66cf6a5b6b6d29ed8f AS base
WORKDIR /src
ENV CGO_ENABLED=0 GOTOOLCHAIN=local
COPY backend/go.mod backend/go.sum ./
RUN go mod download && go mod verify
COPY backend/cmd ./cmd
COPY backend/internal ./internal
COPY backend/migrations ./migrations

# Leave room for the local MySQL containers on a small Docker VM.
# These limits apply to the Go tools only, not the scratch images.
ENV GOFLAGS=-p=1 GOMAXPROCS=2 GOMEMLIMIT=256MiB

FROM base AS check
RUN test -z "$(gofmt -l .)" && go vet ./... && go test -count=1 ./... && go build ./...

FROM base AS build
RUN go build -trimpath -o /out/ ./cmd/api ./cmd/migrate ./cmd/account

FROM base AS release-build
ARG RELEASE_ARCH=arm64
RUN GOOS=linux GOARCH=$RELEASE_ARCH go build -trimpath -buildvcs=false -o /out/ ./cmd/api ./cmd/migrate ./cmd/account

FROM scratch AS release
COPY --from=release-build /out/ /bin/

FROM scratch AS account
COPY --from=build /out/account /account
ENTRYPOINT ["/account"]

FROM scratch AS migrate
COPY --from=build /out/migrate /migrate
ENTRYPOINT ["/migrate"]

FROM scratch AS api
COPY --from=build /out/api /api
ENTRYPOINT ["/api"]
