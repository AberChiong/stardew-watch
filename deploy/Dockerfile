ARG BASE_IMAGE=lixeer/valley-server:v26.5
FROM ${BASE_IMAGE} AS gamebase

FROM mcr.microsoft.com/dotnet/sdk:8.0 AS modbuilder
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && \
    rm -rf /var/lib/apt/lists/*
COPY --from=gamebase ["/content/Stardew Valley", "/game"]

WORKDIR /src/ALOS
COPY vendor/ALOS/ ./
RUN mkdir -p refs /out/ALOS && \
    cp "/game/Stardew Valley.dll" /game/StardewValley.GameData.dll /game/MonoGame.Framework.dll \
       /game/xTile.dll /game/StardewModdingAPI.dll /game/smapi-internal/0Harmony.dll \
       /game/smapi-internal/SMAPI.Toolkit.CoreInterfaces.dll /game/smapi-internal/Newtonsoft.Json.dll refs/ 2>/dev/null || \
    cp "/game/Stardew Valley.dll" /game/StardewValley.GameData.dll /game/MonoGame.Framework.dll \
       /game/xTile.dll /game/StardewModdingAPI.dll /game/smapi-internal/0Harmony.dll refs/ && \
    dotnet build build.csproj -c Release && \
    cp bin/Release/ALOS.dll manifest.json /out/ALOS/

WORKDIR /src/BWF
COPY vendor/BlindWhaleFarmer/ ./
RUN dotnet build BlindWhaleFarmer/BlindWhaleFarmer.csproj -c Release -p:GamePath=/game -p:SmapiPath=/game && \
    mkdir -p /out/BlindWhaleFarmer && \
    cd BlindWhaleFarmer && \
    cp -R bin/Release/net6.0/BlindWhaleFarmer.dll manifest.json guide /out/BlindWhaleFarmer/

ARG VALLEY_SERVER_REPO=https://github.com/Lixeer/ValleyServer.git
ARG VALLEY_SERVER_REF=main
RUN git clone --depth 1 --filter=blob:none --sparse --branch "${VALLEY_SERVER_REF}" "${VALLEY_SERVER_REPO}" /src/valley && \
    cd /src/valley && git sparse-checkout set Mods/ServerCMD Mods/ChatCommand
WORKDIR /src/valley/Mods
RUN set -e; for mod in ServerCMD ChatCommand; do \
        dotnet build "$mod"/*.csproj -c Release -o "/build/$mod" \
            -p:GamePath=/game -p:EnableModDeploy=false -p:EnableModZip=false; \
        mkdir -p "/out/$mod"; \
        cp "/build/$mod/$mod.dll" "$mod/manifest.json" "/out/$mod/"; \
    done

FROM ${BASE_IMAGE} AS runtime
RUN mkdir -p /opt/default-mods && cd "/content/Stardew Valley/Mods" && \
    cp -R ConsoleCommands SaveBackup /opt/default-mods/
COPY --from=modbuilder /out/ /opt/default-mods/
COPY dashboard/ /opt/dashboard/
COPY secretary/ /opt/secretary/
COPY deploy/startapp-lab.sh /startapp.sh
RUN chmod +x /startapp.sh
COPY deploy/startup_preferences.example /opt/default-startup_preferences

FROM runtime AS igpu

ARG VGL_VERSION=3.1.5
ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      libegl1 libgl1 libglx0 libxtst6 libxv1 libglu1-mesa \
      mesa-utils curl ca-certificates && \
    curl -4 -fsSL --connect-timeout 15 --max-time 90 --retry 3 --retry-delay 2 "https://github.com/VirtualGL/virtualgl/releases/download/${VGL_VERSION}/virtualgl_${VGL_VERSION}_amd64.deb" -o /tmp/virtualgl.deb && \
    (dpkg -i /tmp/virtualgl.deb || apt-get install -f -y --no-install-recommends) && \
    rm -f /tmp/virtualgl.deb && \
    rm -rf /var/lib/apt/lists/*
