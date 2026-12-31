-- CreateSchema
CREATE SCHEMA IF NOT EXISTS "public";

-- CreateTable
CREATE TABLE "albums" (
    "albumid" SERIAL NOT NULL,
    "artistid" INTEGER NOT NULL,
    "name" TEXT NOT NULL,
    "uri" TEXT NOT NULL,

    CONSTRAINT "albums_pkey" PRIMARY KEY ("albumid")
);

-- CreateTable
CREATE TABLE "artistgenres" (
    "id" SERIAL NOT NULL,
    "artistid" INTEGER NOT NULL,
    "gid" INTEGER NOT NULL,

    CONSTRAINT "artistgenres_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "artists" (
    "artistid" SERIAL NOT NULL,
    "name" TEXT NOT NULL,
    "uri" TEXT NOT NULL,

    CONSTRAINT "artists_pkey" PRIMARY KEY ("artistid")
);

-- CreateTable
CREATE TABLE "genres" (
    "gid" SERIAL NOT NULL,
    "name" TEXT NOT NULL,

    CONSTRAINT "genres_pkey" PRIMARY KEY ("gid")
);

-- CreateTable
CREATE TABLE "plays" (
    "playid" SERIAL NOT NULL,
    "time" TIMESTAMP(3) NOT NULL,
    "songid" INTEGER NOT NULL,
    "userid" INTEGER NOT NULL,

    CONSTRAINT "plays_pkey" PRIMARY KEY ("playid")
);

-- CreateTable
CREATE TABLE "songs" (
    "songid" SERIAL NOT NULL,
    "explicit" BOOLEAN NOT NULL,
    "albumid" INTEGER NOT NULL,
    "artistid" INTEGER NOT NULL,
    "name" TEXT NOT NULL,
    "uri" TEXT NOT NULL,
    "duration_ms" INTEGER NOT NULL,

    CONSTRAINT "songs_pkey" PRIMARY KEY ("songid")
);

-- CreateTable
CREATE TABLE "users" (
    "userid" SERIAL NOT NULL,
    "name" TEXT NOT NULL,
    "email" TEXT NOT NULL,
    "token" TEXT NOT NULL,
    "refreshtoken" TEXT NOT NULL,
    "redirecturl" TEXT NOT NULL,
    "uri" TEXT NOT NULL,
    "report_weekly" BOOLEAN NOT NULL DEFAULT false,
    "report_monthly" BOOLEAN NOT NULL DEFAULT false,
    "allow_public_display" BOOLEAN NOT NULL DEFAULT false,

    CONSTRAINT "users_pkey" PRIMARY KEY ("userid")
);

-- CreateTable
CREATE TABLE "playlists" (
    "playlistid" SERIAL NOT NULL,
    "userid" INTEGER NOT NULL,
    "parameters" JSONB NOT NULL,
    "created" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "last_update" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "uri" TEXT NOT NULL,
    "active" BOOLEAN NOT NULL DEFAULT true,

    CONSTRAINT "playlists_pkey" PRIMARY KEY ("playlistid")
);

-- CreateIndex
CREATE UNIQUE INDEX "genres_name_key" ON "genres"("name");

-- CreateIndex
CREATE UNIQUE INDEX "plays_time_songid_userid_key" ON "plays"("time", "songid", "userid");

-- AddForeignKey
ALTER TABLE "albums" ADD CONSTRAINT "albums_artistid_fkey" FOREIGN KEY ("artistid") REFERENCES "artists"("artistid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "artistgenres" ADD CONSTRAINT "artistgenres_artistid_fkey" FOREIGN KEY ("artistid") REFERENCES "artists"("artistid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "artistgenres" ADD CONSTRAINT "artistgenres_gid_fkey" FOREIGN KEY ("gid") REFERENCES "genres"("gid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "plays" ADD CONSTRAINT "plays_songid_fkey" FOREIGN KEY ("songid") REFERENCES "songs"("songid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "plays" ADD CONSTRAINT "plays_userid_fkey" FOREIGN KEY ("userid") REFERENCES "users"("userid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "songs" ADD CONSTRAINT "songs_albumid_fkey" FOREIGN KEY ("albumid") REFERENCES "albums"("albumid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "songs" ADD CONSTRAINT "songs_artistid_fkey" FOREIGN KEY ("artistid") REFERENCES "artists"("artistid") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "playlists" ADD CONSTRAINT "playlists_userid_fkey" FOREIGN KEY ("userid") REFERENCES "users"("userid") ON DELETE RESTRICT ON UPDATE CASCADE;

