.pragma library
// =============================================================
// title:       translations
// description: Texts of the sysdeck widget in each language; the English text is the source and the key, as in gettext
// author:      João R C Almeida
// created:     2026-12-23
// type:        read
// usage:       import "translations.js" as Tr, then Tr.tr(lang, "Refresh now") or Tr.tr(lang, "%1 free", [text])
// =============================================================
//
// The widget does not use KDE's i18n(): it follows the language of the whole Plasma process and cannot be chosen per
// widget. Here the language is a widget setting, and "system" follows the interface languages of Plasma.
// Another language: one more entry in CATALOG, in resolve() and in configGeneral.qml.

var CATALOG = {
    "pt_BR": {
        "Machine": "Máquina",
        "1 warning": "1 aviso",
        "%1 warnings": "%1 avisos",
        "Updating…": "Atualizando…",
        "Loading…": "Carregando…",
        "Refresh now": "Atualizar agora",
        "Back": "Voltar",
        "No data": "sem dado",
        "Collecting…": "Coletando…",
        "%1 s": "%1 s",
        "%1 min": "%1 min",
        "%1 h": "%1 h",
        "%1 d": "%1 d",
        "%1 ago": "há %1",
        "%1 d %2 h": "%1 d %2 h",
        "%1 h %2 min": "%1 h %2 min",
        "today": "hoje",
        "1 day ago": "há 1 dia",
        "%1 days ago": "há %1 dias",
        "Internet": "Internet",
        "offline": "sem rede",
        "on": "ligada",
        "off": "desligada",
        "Could not read the data: %1": "Não foi possível ler os dados: %1",
        "System": "Sistema",
        "Processor": "Processador",
        "Usage": "Uso",
        "Temperature": "Temperatura",
        "Memory": "Memória",
        "%1 of %2": "%1 de %2",
        "Graphics card": "Placa de vídeo",
        "Idle": "Em repouso",
        "In use": "Em uso",
        "Disks": "Discos",
        " and ": " e ",
        "%1 free": "%1 livres",
        "%1 of %2 disks": "%1 de %2 discos",
        "out": "fora",
        "failing": "falhando",
        "%1 pending": "%1 pend.",
        "%1 sect.": "%1 set.",
        "healthy": "saudável",
        "checking": "verificando",
        "repairing": "reparando",
        "syncing": "sincronizando",
        "rebuilding": "reconstruindo",
        "reshaping": "remodelando",
        "Updates": "Atualizar",
        "read %1": "lido %1",
        "Failures": "Falhas",
        "service": "serviço",
        "services": "serviços",
        "Restart": "Reiniciar",
        "Yes": "Sim",
        "No": "Não",
        "new kernel": "kernel novo",
        "libraries": "bibliotecas",
        "Charging": "Carregando",
        "On battery": "Na bateria",
        "Full": "Cheia",
        "Plugged in": "Na tomada",
        "Battery": "Bateria",
        "Charge": "Carga",
        "Wear": "Desgaste",
        "of the design capacity": "da capacidade original",
        "%1 at %2": "%1 a %2",
        "%1: %2 of %3 disks": "%1: %2 de %3 discos",
        "Disk %1 is failing": "Disco %1 falhando",
        "Disk %1: reallocated sectors went from %2 to %3": "Disco %1: setores realocados foram de %2 para %3",
        "%1 is %2 full": "%1: %2 ocupado",
        "RAM at %1": "RAM em %1",
        "1 service failed: %1": "1 serviço com falha: %1",
        "%1 services failed": "%1 serviços com falha",
        "New kernel installed: restart when you can": "Kernel novo instalado: reinicie quando puder",
        "Core libraries updated: restart when you can": "Bibliotecas do sistema atualizadas: reinicie quando puder",
        "Last backup was %1": "Último backup foi %1",
        "Disk %1": "Disco %1",
        "%1 is too hot": "%1 quente demais",
        "%1 for over a minute (limit %2)": "%1 por mais de um minuto (limite %2)",
        "%1 lost a disk": "%1 perdeu um disco",
        "%1 of %2 disks working": "%1 de %2 discos funcionando",
        "Disk %1: more reallocated sectors": "Disco %1: mais setores realocados",
        "From %1 to %2": "De %1 para %2",
        "%1 is almost full": "%1 quase cheio",
        "%1 used, %2 free": "%1 usado, %2 livres",
        "Top programs": "Quem mais consome",
        "Waiting time (programs stuck in line)": "Tempo de espera (programas travados na fila)",
        "%1 cores": "%1 núcleos",
        "usage %1": "uso %1",
        "Temperature, last hour": "Temperatura, última hora",
        "Usage per core": "Uso por núcleo",
        "RAM, last hour": "RAM, última hora",
        "Power draw": "Consumo",
        "Reading": "Leitura",
        "Writing": "Escrita",
        "NVMe temperature": "Temperatura do NVMe",
        "Space": "Espaço",
        "Used": "Usado",
        "Free": "Livre",
        "Total": "Total",
        "Verification": "Verificação",
        "none running": "nenhuma em andamento",
        "Disk": "Disco",
        "Temp.": "Temp.",
        "Hours": "Horas",
        "Realloc.": "Realoc.",
        "Pending": "Pend.",
        "State": "Estado",
        "Serial numbers": "Números de série",
        "No failed services": "Nenhum serviço com falha",
        "user": "usuário",
        "Failed services": "Serviços com falha",
        "%1, read %2": "%1, lido %2",
        "Up for": "Ligado há",
        "Cycles": "Ciclos",
        "stopped": "parado",
        "%1 disks": "%1 discos",
        "%1 is stopped": "%1 parado",
        "The array %1 is not running": "O arranjo %1 não está rodando",
        "Device": "Aparelho",
        "Read": "Lido",
        "The readings stopped: no new data": "As leituras pararam: sem dado novo",
        "General": "Geral",
        "Language:": "Idioma:",
        "System default": "Padrão do sistema",
        "Limits (yellow, red):": "Limites (amarelo, vermelho):",
        "Processor (°C):": "Processador (°C):",
        "Graphics card (°C):": "Placa de vídeo (°C):",
        "NVMe (°C):": "NVMe (°C):",
        "Hard disks (°C):": "HDs (°C):",
        "RAM in use (%):": "RAM usada (%):",
        "Disk space in use (%):": "Disco usado (%):",
        "Mount points:": "Pontos de montagem:",
        "separated by commas; shown only when mounted": "separados por vírgula; aparecem só se montados",
        "Services to ignore:": "Serviços a ignorar:",
        "patterns separated by commas": "padrões separados por vírgula",
        "Cards:": "Cards:",
        "Last backup file:": "Arquivo do último backup:",
        "file whose modification date is the last backup; empty hides it": "arquivo cuja data de modificação é a do último backup; vazio esconde",
        "Backup turns yellow after (days):": "Backup fica amarelo depois de (dias):"
    }
};

// "en" or "pt_BR", from the setting or, with "system", from the interface languages
function resolve(setting, uiLanguages) {
    if (setting === "en" || setting === "pt_BR")
        return setting;
    var languages = uiLanguages || [];
    for (var i = 0; i < languages.length; i++) {
        var name = String(languages[i]).toLowerCase();
        if (name.indexOf("pt") === 0)
            return "pt_BR";
        if (name.indexOf("en") === 0)
            return "en";
    }
    return "en";
}

// Text in the language, with %1, %2... replaced by args; a text missing from the catalog stays in English.
function tr(lang, text, args) {
    var catalog = CATALOG[lang] || {};
    var result = catalog.hasOwnProperty(text) ? catalog[text] : text;
    if (!args)
        return result;
    return result.replace(/%(\d+)/g, function (match, number) {
        var value = args[number - 1];
        return value === undefined ? match : String(value);
    });
}
