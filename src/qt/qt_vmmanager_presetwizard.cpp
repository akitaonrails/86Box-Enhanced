/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          VM Manager preset wizard.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#include "qt_vmmanager_presetwizard.hpp"
#include "qt_romdownloader.hpp"
#include "qt_deviceconfig.hpp"
#include "qt_vmmanager_config.hpp"

#include <QApplication>
#include <QButtonGroup>
#include <QComboBox>
#include <QDebug>
#include <QDesktopServices>
#include <QDir>
#include <QEvent>
#include <QEventLoop>
#include <QFile>
#include <QFileDialog>
#include <QFormLayout>
#include <QFrame>
#include <QGroupBox>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QProgressDialog>
#include <QPushButton>
#include <QRadioButton>
#include <QRegularExpression>
#include <QSignalBlocker>
#include <QSplitter>
#include <QStackedWidget>
#include <QUrl>
#include <QVBoxLayout>

extern "C" {
#include <86box/86box.h>
#include <86box/device.h>
#include <86box/machine.h>
#include <86box/sound.h>
#include <86box/video.h>
#include "cpu_table.h"
}

static constexpr int RolePreset = Qt::UserRole;
static constexpr int RoleOs     = Qt::UserRole + 1;
static const QString NoOs       = QStringLiteral("-");

bool
VMManagerPresetWizard::loadCatalog(PresetCatalog &catalog, QString *error)
{
    QFile f(QStringLiteral(":/presets/catalog.json"));
    if (!f.open(QIODevice::ReadOnly)) {
        if (error)
            *error = tr("The preset catalog is missing from this build.");
        return false;
    }
    return catalog.load(f.readAll(), error);
}

// Where a user reads how to set the library and ROMs up (the "Keeping the library on another disk
// or a NAS" section and the ones around it).
static const char *SETUP_GUIDE_URL = "https://github.com/akitaonrails/86Box-Enhanced/blob/master/docs/preset-library.md#1-where-86box-keeps-things";

static QString
configuredLibrary()
{
    // $INFINITEPC_ROOT, then the folder chosen in the wizard, then <data dir>/86Box/library.
    if (qEnvironmentVariableIsSet("INFINITEPC_ROOT"))
        return PresetLibrary::defaultRoot();
    const VMManagerConfig config(VMManagerConfig::ConfigType::General);
    const auto            path = config.getStringValue(QStringLiteral("preset_library"));
    return path.isEmpty() ? PresetLibrary::defaultRoot() : path;
}

VMManagerPresetWizard::VMManagerPresetWizard(QWidget *parent)
    : QDialog(parent)
    , library_(configuredLibrary())
{
    setWindowTitle(tr("New machine from a preset"));
    resize(1100, 720);

    QString error;
    if (!loadCatalog(catalog_, &error))
        qWarning() << "Preset catalog:" << error;

    auto *layout = new QVBoxLayout(this);
    title_       = new QLabel;
    QFont f      = title_->font();
    f.setPointSizeF(f.pointSizeF() * 1.4);
    f.setBold(true);
    title_->setFont(f);
    layout->addWidget(title_);

    pages_ = new QStackedWidget;
    pages_->addWidget(buildMachinePage());
    pages_->addWidget(buildOsPage());
    pages_->addWidget(buildNamePage());
    layout->addWidget(pages_, 1);

    auto *buttons = new QHBoxLayout;
    buttons->addStretch();
    backBtn_         = new QPushButton(tr("< &Back"));
    nextBtn_         = new QPushButton(tr("&Next >"));
    auto *cancelBtn  = new QPushButton(tr("Cancel"));
    nextBtn_->setDefault(true);
    buttons->addWidget(backBtn_);
    buttons->addWidget(nextBtn_);
    buttons->addWidget(cancelBtn);
    layout->addLayout(buttons);
    connect(backBtn_, &QPushButton::clicked, this, &VMManagerPresetWizard::back);
    connect(nextBtn_, &QPushButton::clicked, this, &VMManagerPresetWizard::next);
    connect(cancelBtn, &QPushButton::clicked, this, &QDialog::reject);

    fillPresets();
    refreshSetupCard();
    showPage(PageMachine);
}

VMManagerPresetWizard::~VMManagerPresetWizard() = default;

// ---------------------------------------------------------------- machine page

QWidget *
VMManagerPresetWizard::buildMachinePage()
{
    auto *page   = new QWidget;
    auto *layout = new QVBoxLayout(page);

    // Shown when the library or the ROMs aren't there yet, so a first-time user isn't left with
    // greyed-out computers and blank disks without knowing why.
    setupCard_ = new QFrame;
    setupCard_->setObjectName(QStringLiteral("setupCard"));
    setupCard_->setStyleSheet(QStringLiteral("#setupCard { border: 1px solid palette(highlight); border-radius: 6px; "
                                             "background: palette(alternate-base); }"));
    auto *cl   = new QVBoxLayout(setupCard_);
    setupText_ = new QLabel;
    setupText_->setWordWrap(true);
    setupText_->setTextFormat(Qt::RichText);
    cl->addWidget(setupText_);
    auto *cb       = new QHBoxLayout;
    auto *guideBt  = new QPushButton(tr("Open the setup guide"));
    auto *chooseBt = new QPushButton(tr("Choose library folder…"));
    setupRoms_     = new QPushButton(tr("Download ROMs…"));
    auto *recheck  = new QPushButton(tr("Check again"));
    cb->addWidget(guideBt);
    cb->addWidget(chooseBt);
    cb->addWidget(setupRoms_);
    cb->addWidget(recheck);
    cb->addStretch();
    cl->addLayout(cb);
    layout->addWidget(setupCard_);
    connect(guideBt, &QPushButton::clicked, this, []() { QDesktopServices::openUrl(QUrl(QString::fromLatin1(SETUP_GUIDE_URL))); });
    connect(chooseBt, &QPushButton::clicked, this, &VMManagerPresetWizard::chooseLibrary);
    connect(setupRoms_, &QPushButton::clicked, this, &VMManagerPresetWizard::downloadRoms);
    connect(recheck, &QPushButton::clicked, this, [this]() {
        setLibrary(library_.root());
        fillPresets();
    });

    auto *filters = new QHBoxLayout;
    era_          = new QComboBox;
    era_->addItem(tr("All eras"), QString());
    for (const auto &e : catalog_.eras())
        era_->addItem(QStringLiteral("%1 — %2").arg(e.range, e.title), e.id);
    order_ = new QComboBox;
    order_->addItem(tr("High-end first"), static_cast<int>(PresetCatalog::Order::HighEndFirst));
    order_->addItem(tr("Most popular first"), static_cast<int>(PresetCatalog::Order::PopularFirst));
    filters->addWidget(new QLabel(tr("Era:")));
    filters->addWidget(era_, 1);
    filters->addWidget(new QLabel(tr("Sort:")));
    filters->addWidget(order_);
    layout->addLayout(filters);

    auto *split = new QSplitter;
    presetList_ = new QListWidget;
    presetList_->setViewMode(QListView::IconMode);
    presetList_->setIconSize(QSize(176, 132));
    presetList_->setGridSize(QSize(196, 212));
    presetList_->setResizeMode(QListView::Adjust);
    presetList_->setMovement(QListView::Static);
    presetList_->setWordWrap(true);
    split->addWidget(presetList_);

    auto *detail = new QWidget;
    auto *dl     = new QVBoxLayout(detail);
    presetArt_   = new QLabel;
    presetArt_->setAlignment(Qt::AlignCenter);
    // The picture takes the room the text leaves, and is redrawn to fit it (see eventFilter).
    presetArt_->setMinimumSize(160, 120);
    presetArt_->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Ignored);
    presetArt_->installEventFilter(this);
    presetText_ = new QLabel;
    presetText_->setWordWrap(true);
    presetText_->setTextFormat(Qt::RichText);
    presetText_->setAlignment(Qt::AlignTop | Qt::AlignLeft);
    romStatus_ = new QLabel;
    romStatus_->setWordWrap(true);
    romButton_ = new QPushButton(tr("Download ROMs…"));
    dl->addWidget(presetArt_, 1);
    dl->addWidget(presetText_);
    dl->addWidget(romStatus_);
    dl->addWidget(romButton_, 0, Qt::AlignLeft);
    split->addWidget(detail);
    split->setStretchFactor(0, 3);
    split->setStretchFactor(1, 2);
    layout->addWidget(split, 1);

    connect(era_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, &VMManagerPresetWizard::fillPresets);
    connect(order_, QOverload<int>::of(&QComboBox::currentIndexChanged), this, &VMManagerPresetWizard::fillPresets);
    connect(presetList_, &QListWidget::currentItemChanged, this, &VMManagerPresetWizard::presetChanged);
    connect(presetList_, &QListWidget::itemDoubleClicked, this, &VMManagerPresetWizard::next);
    connect(romButton_, &QPushButton::clicked, this, &VMManagerPresetWizard::downloadRoms);
    return page;
}

QPixmap
VMManagerPresetWizard::art(const Preset &p, const QSize &size)
{
    const auto key = QStringLiteral("%1@%2x%3").arg(p.id).arg(size.width()).arg(size.height());
    if (const auto it = artCache_.constFind(key); it != artCache_.constEnd())
        return *it;
    QPixmap pm(QStringLiteral(":/presets/") + p.art);
    if (!pm.isNull())
        pm = pm.scaled(size * devicePixelRatioF(), Qt::KeepAspectRatio, Qt::SmoothTransformation);
    pm.setDevicePixelRatio(devicePixelRatioF());
    artCache_.insert(key, pm);
    return pm;
}

QString
VMManagerPresetWizard::machineProblem(const Preset &p) const
{
    const int m = machine_get_machine_from_internal_name(p.machine.toUtf8().constData());
    if (m < 0)
        return tr("This build doesn't have the %1 motherboard.").arg(p.machine);
    if (romsMissing(p))
        return tr("The ROM files for this motherboard are missing.");
    return {};
}

bool
VMManagerPresetWizard::romsMissing(const Preset &p)
{
    const int m = machine_get_machine_from_internal_name(p.machine.toUtf8().constData());
    return m >= 0 && !machine_available(m);
}

void
VMManagerPresetWizard::fillPresets()
{
    const auto keep  = presetList_->currentItem() ? presetList_->currentItem()->data(RolePreset).toString() : QString();
    const auto order = static_cast<PresetCatalog::Order>(order_->currentData().toInt());
    presetList_->clear();
    QListWidgetItem *select = nullptr;
    // "All eras" keeps the eras in time order and sorts inside each.
    QList<const Preset *> list;
    if (era_->currentData().toString().isEmpty())
        for (const auto &e : catalog_.eras())
            list += catalog_.presets(e.id, order);
    else
        list = catalog_.presets(era_->currentData().toString(), order);
    for (const auto *p : list) {
        auto *item = new QListWidgetItem(QIcon(art(*p, QSize(176, 132))), p->name);
        item->setToolTip(QStringLiteral("%1 (%2)").arg(p->name).arg(p->year));
        item->setData(RolePreset, p->id);
        item->setTextAlignment(Qt::AlignHCenter | Qt::AlignTop);
        if (!machineProblem(*p).isEmpty())
            item->setForeground(palette().color(QPalette::Disabled, QPalette::Text));
        presetList_->addItem(item);
        if (p->id == keep)
            select = item;
    }
    presetList_->setCurrentItem(select ? select : presetList_->item(0));
}

static QString
cpuText(const Preset &p)
{
    const auto *family = cpu_get_family(p.cpuFamily.toUtf8().constData());
    const auto  name   = family ? QStringLiteral("%1 %2").arg(QString::fromUtf8(family->manufacturer), QString::fromUtf8(family->name))
                                : p.cpuFamily;
    return QStringLiteral("%1 at %2 MHz").arg(name).arg(static_cast<double>(p.cpuSpeed) / 1e6, 0, 'f', p.cpuSpeed % 1000000 ? 2 : 0);
}

// The name 86Box shows in Settings for a card, or the internal name if this build lacks it.
static QString
cardName(const QString &internal, bool video)
{
    if (internal.isEmpty())
        return {};
    auto       name = internal.toUtf8();
    const int  c    = video ? video_get_video_from_internal_name(name.data()) : sound_card_get_from_internal_name(name.constData());
    // Both lookups answer 0 ("none") for a name they don't know.
    const auto *dev = video ? video_card_getdevice(c) : sound_card_getdevice(c);
    if (!dev || !dev->internal_name || internal != QLatin1String(dev->internal_name))
        return internal;
    return DeviceConfig::DeviceName(dev, name.constData(), 1);
}

static QString
memText(int kb)
{
    return kb >= 1024 ? QStringLiteral("%1 MB").arg(kb / 1024) : QStringLiteral("%1 KB").arg(kb);
}

void
VMManagerPresetWizard::showArt()
{
    const auto *p = currentPreset();
    if (p)
        presetArt_->setPixmap(art(*p, presetArt_->size().boundedTo(QSize(440, 330))));
}

bool
VMManagerPresetWizard::eventFilter(QObject *watched, QEvent *event)
{
    if (watched == presetArt_ && event->type() == QEvent::Resize)
        showArt();
    return QDialog::eventFilter(watched, event);
}

void
VMManagerPresetWizard::presetChanged()
{
    const auto *p = currentPreset();
    if (!p) {
        presetArt_->clear();
        presetText_->clear();
        romStatus_->clear();
        romButton_->hide();
        updateButtons();
        return;
    }
    showArt();
    const int   m       = machine_get_machine_from_internal_name(p->machine.toUtf8().constData());
    const char *board   = m >= 0 ? machine_getname(m) : nullptr;
    QString     specs   = QStringLiteral("<table cellspacing=2>");
    const auto  row     = [&specs](const QString &k, const QString &v) {
        if (!v.isEmpty())
            specs += QStringLiteral("<tr><td><b>%1</b>&nbsp;&nbsp;</td><td>%2</td></tr>").arg(k.toHtmlEscaped(), v.toHtmlEscaped());
    };
    row(tr("Motherboard"), board ? QString::fromUtf8(board) : p->machine);
    row(tr("Processor"), cpuText(*p));
    row(tr("Memory"), memText(p->totalRamKb()));
    row(tr("Video"), cardName(p->video, true));
    row(tr("Sound"), cardName(p->sound, false));
    row(tr("Storage"), PresetCatalog::storageText(*p));
    specs += QStringLiteral("</table>");
    presetText_->setText(QStringLiteral("<h2>%1 <small>(%2)</small></h2><p>%3</p>%4")
                             .arg(p->name.toHtmlEscaped())
                             .arg(p->year)
                             .arg(p->blurb.toHtmlEscaped(), specs));

    const auto problem = machineProblem(*p);
    romStatus_->setText(problem.isEmpty() ? tr("ROMs: installed.") : problem);
    romButton_->setVisible(romsMissing(*p));
    updateButtons();
}

void
VMManagerPresetWizard::downloadRoms()
{
    downloadPinnedRoms(this);
    fillPresets();
    refreshSetupCard();
}

bool
VMManagerPresetWizard::libraryHasMasters() const
{
    const QDir hdd(QDir(library_.root()).filePath(QStringLiteral("images/hdd")));
    return !hdd.entryList(QDir::Dirs | QDir::NoDotAndDotDot).isEmpty();
}

void
VMManagerPresetWizard::refreshSetupCard()
{
    int total = 0, noRoms = 0;
    for (const auto *p : catalog_.presets(QString(), PresetCatalog::Order::HighEndFirst)) {
        total++;
        noRoms += romsMissing(*p) ? 1 : 0;
    }
    const auto where   = QDir::toNativeSeparators(library_.root()).toHtmlEscaped();
    const bool library = libraryHasMasters();
    QStringList items;
    if (!QDir(library_.root()).exists())
        items << tr("<li><b>No preset library at %1.</b> That folder holds the pre-installed hard disks "
                    "(<i>images/hdd</i>) and install media; without it every system is installed from its own "
                    "disks. If your library is on another disk or a NAS, make that folder a symbolic link to "
                    "it (the setup guide shows how), or choose the library's folder here.</li>")
                     .arg(where);
    else if (!library)
        items << tr("<li><b>The preset library at %1 has no pre-installed hard disks</b> (no <i>images/hdd</i> "
                    "folder). Check that it's the right folder, and that the share it links to is mounted.</li>")
                     .arg(where);
    if (noRoms == total)
        items << tr("<li><b>The 86Box ROM files are missing</b>, so no computer can be chosen yet. "
                    "Download ROMs fetches the set this catalog was tested with.</li>");
    else if (noRoms > 0)
        items << tr("<li>%n computer(s) lack their ROM files. Download ROMs fetches the set this catalog was "
                    "tested with.</li>", nullptr, noRoms);
    setupRoms_->setVisible(noRoms > 0);
    setupCard_->setVisible(!items.isEmpty());
    setupText_->setText(tr("<p><b>Before you start</b></p><ul>%1</ul>").arg(items.join(QString())));
}

bool
VMManagerPresetWizard::downloadPinnedRoms(QWidget *parent)
{
    PresetCatalog catalog;
    QString       error;
    if (!loadCatalog(catalog, &error)) {
        QMessageBox::warning(parent, tr("Download ROMs"), error);
        return false;
    }
    const auto &roms = catalog.roms();
    const QUrl  url(roms.url);
    if (!url.isValid())
        return false;
    const auto answer = QMessageBox::question(parent, tr("Download ROMs"),
                                              tr("Download the ROM set this build was tested with (%1) from GitHub into %2?")
                                                  .arg(roms.version, QDir::toNativeSeparators(RomDownloader::userRomDir())));
    if (answer != QMessageBox::Yes)
        return false;

    QProgressDialog progress(tr("Downloading ROMs…"), tr("Cancel"), 0, 0, parent);
    progress.setWindowModality(Qt::WindowModal);
    progress.setMinimumDuration(0);
    RomDownloader downloader(url, roms.sha256, roms.version);
    QEventLoop    loop;
    bool          ok = false;
    QString       message;
    connect(&downloader, &RomDownloader::progress, &progress, [&progress](qint64 got, qint64 total) {
        progress.setMaximum(total > 0 ? static_cast<int>(total / 1024) : 0);
        progress.setValue(static_cast<int>(got / 1024));
    });
    connect(&progress, &QProgressDialog::canceled, &loop, [&downloader, &loop]() {
        downloader.cancel();
        loop.quit();
    });
    connect(&downloader, &RomDownloader::finished, &loop, [&](bool done, const QString &text) {
        ok      = done;
        message = text;
        loop.quit();
    });
    downloader.start();
    if (!downloader.isFinished())
        loop.exec();
    progress.close();
    if (message.isEmpty())
        return false; // cancelled
    if (ok)
        QMessageBox::information(parent, tr("Download ROMs"), message);
    else
        QMessageBox::warning(parent, tr("Download ROMs"), message);
    return ok;
}

// ---------------------------------------------------------------- OS page

QWidget *
VMManagerPresetWizard::buildOsPage()
{
    auto *page  = new QWidget;
    auto *outer = new QVBoxLayout(page);

    // The library comes first: it decides which systems come pre-installed.
    auto *lib    = new QHBoxLayout;
    libraryPath_ = new QLineEdit(library_.root());
    auto *browse = new QPushButton(tr("Browse…"));
    lib->addWidget(new QLabel(tr("Preset library:")));
    lib->addWidget(libraryPath_, 1);
    lib->addWidget(browse);
    outer->addLayout(lib);
    libraryNote_ = new QLabel;
    libraryNote_->setWordWrap(true);
    libraryNote_->setOpenExternalLinks(true);
    outer->addWidget(libraryNote_);
    connect(browse, &QPushButton::clicked, this, &VMManagerPresetWizard::chooseLibrary);
    connect(libraryPath_, &QLineEdit::editingFinished, this, [this]() { setLibrary(libraryPath_->text()); });

    auto *split = new QHBoxLayout;
    outer->addLayout(split, 1);
    osList_     = new QListWidget;
    osList_->setMinimumWidth(320);
    osList_->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    osList_->setTextElideMode(Qt::ElideRight);
    split->addWidget(osList_, 2);

    auto *detail = new QWidget;
    auto *dl     = new QVBoxLayout(detail);
    osText_      = new QLabel;
    osText_->setWordWrap(true);
    osText_->setTextFormat(Qt::RichText);
    osText_->setAlignment(Qt::AlignTop | Qt::AlignLeft);
    dl->addWidget(osText_);

    useMaster_   = new QRadioButton(tr("Use a copy of the pre-installed hard disk (ready to boot)"));
    useMedia_    = new QRadioButton(tr("Install it myself from its disks"));
    auto *choice = new QButtonGroup(this);
    choice->addButton(useMaster_);
    choice->addButton(useMedia_);
    dl->addWidget(useMaster_);
    dl->addWidget(useMedia_);

    mediaBox_    = new QGroupBox(tr("Install media"));
    auto *ml     = new QVBoxLayout(mediaBox_);
    sourceLinks_ = new QVBoxLayout;
    ml->addLayout(sourceLinks_);
    auto *mb       = new QHBoxLayout;
    auto *importBt = new QPushButton(tr("Import a downloaded archive…"));
    auto *openBt   = new QPushButton(tr("Open media folder"));
    mb->addWidget(importBt);
    mb->addWidget(openBt);
    mb->addStretch();
    ml->addLayout(mb);
    mediaText_ = new QLabel;
    mediaText_->setWordWrap(true);
    ml->addWidget(mediaText_);
    dl->addWidget(mediaBox_);
    dl->addStretch();
    split->addWidget(detail, 3);

    connect(osList_, &QListWidget::currentItemChanged, this, &VMManagerPresetWizard::osChanged);
    connect(useMaster_, &QRadioButton::toggled, this, &VMManagerPresetWizard::osChanged);
    connect(importBt, &QPushButton::clicked, this, &VMManagerPresetWizard::importArchive);
    connect(openBt, &QPushButton::clicked, this, &VMManagerPresetWizard::openMediaFolder);
    return page;
}

void
VMManagerPresetWizard::fillOses()
{
    const auto *p = currentPreset();
    osList_->clear();
    if (!p)
        return;
    auto *none = new QListWidgetItem(tr("No operating system (blank hard disk)"));
    none->setData(RoleOs, NoOs);
    QListWidgetItem *first     = nullptr;
    QListWidgetItem *installed = nullptr;
    // The preset's own list first (best first), then everything else, greyed with the reason.
    for (const auto &id : p->os) {
        const auto *os = catalog_.os(id);
        QString     label = os->name;
        if (p->tuned.contains(id))
            label = QStringLiteral("★ ") + label;
        const bool hasMaster = !library_.masterDir(p->id, id).isEmpty();
        if (hasMaster)
            label += tr("  — pre-installed");
        auto *item = new QListWidgetItem(label);
        if (hasMaster && !installed)
            installed = item;
        item->setData(RoleOs, id);
        if (p->untested.contains(id))
            item->setToolTip(tr("Not tested on this machine yet."));
        osList_->addItem(item);
        if (!first)
            first = item;
    }
    osList_->addItem(none);
    auto *header = new QListWidgetItem(tr("Not for this machine:"));
    header->setFlags(Qt::NoItemFlags);
    QFont bold = header->font();
    bold.setBold(true);
    header->setFont(bold);
    osList_->addItem(header);
    for (const auto &os : catalog_.systems()) {
        if (p->os.contains(os.id))
            continue;
        auto why = PresetCatalog::blockedReason(*p, os);
        if (why.isEmpty())
            why = tr("Not offered for this machine.");
        auto *item = new QListWidgetItem(QStringLiteral("   %1").arg(os.name));
        item->setToolTip(why);
        item->setData(RoleOs, os.id);
        item->setFlags(item->flags() & ~(Qt::ItemIsSelectable | Qt::ItemIsEnabled));
        osList_->addItem(item);
    }
    osList_->setCurrentItem(installed ? installed : first ? first : none);

    int masters = 0;
    for (const auto &id : p->os)
        masters += library_.masterDir(p->id, id).isEmpty() ? 0 : 1;
    const auto where = QDir::toNativeSeparators(library_.root());
    if (!QDir(library_.root()).exists())
        libraryNote_->setText(tr("<b>The preset library folder %1 does not exist.</b> Choose the folder that holds "
                                 "your pre-installed disks (its <i>images/hdd</i> folder) to get ready-to-boot machines. "
                                 "<a href=\"%2\">How to set up the library</a>")
                                  .arg(where.toHtmlEscaped(), QString::fromLatin1(SETUP_GUIDE_URL)));
    else if (masters == 0)
        libraryNote_->setText(tr("<b>No pre-installed disks for this computer in %1.</b> Choose another library "
                                 "folder, or install a system yourself from its disks. "
                                 "<a href=\"%2\">How to set up the library</a>")
                                  .arg(where.toHtmlEscaped(), QString::fromLatin1(SETUP_GUIDE_URL)));
    else
        libraryNote_->setText(tr("%n system(s) come pre-installed for this computer.", nullptr, masters));
}

static QString
sourceLabel(const PresetSource &s)
{
    if (s.kind == QLatin1String("winworld"))
        return VMManagerPresetWizard::tr("Get it from WinWorld");
    if (s.kind == QLatin1String("winworld-bootdisk"))
        return VMManagerPresetWizard::tr("Boot disk from WinWorld");
    if (s.kind == QLatin1String("official"))
        return VMManagerPresetWizard::tr("Download from the official site");
    if (s.kind.startsWith(QLatin1String("byo")))
        return VMManagerPresetWizard::tr("Use your own copy (how to)");
    return s.kind;
}

void
VMManagerPresetWizard::osChanged()
{
    const auto *p  = currentPreset();
    const auto *os = currentOs();
    while (auto *it = sourceLinks_->takeAt(0)) {
        delete it->widget();
        delete it;
    }
    if (!p || !os) {
        osText_->setText(tr("<p>The machine gets an empty hard disk. Install any system you like with "
                            "<b>Media</b> in the machine's menu, or change the hardware in <b>Settings</b>.</p>"));
        useMaster_->hide();
        useMedia_->hide();
        mediaBox_->hide();
        updateButtons();
        return;
    }
    QString html = QStringLiteral("<h2>%1 <small>(%2)</small></h2>").arg(os->name.toHtmlEscaped()).arg(os->year);
    if (!os->note.isEmpty())
        html += QStringLiteral("<p>%1</p>").arg(os->note.toHtmlEscaped());
    const bool hasMaster = !library_.masterDir(p->id, os->id).isEmpty();
    if (os->requiresOs == QLatin1String("dos"))
        html += hasMaster ? tr("<p>Runs on top of DOS. The pre-installed disk has DOS on it already; to install it "
                               "yourself, install DOS on the machine first.</p>")
                          : tr("<p>Runs on top of DOS: install DOS on the machine first.</p>");
    if (os->serial)
        html += tr("<p>Installing it from its disks asks for a product key.</p>");
    osText_->setText(html);

    const auto mediaReason = PresetCatalog::mediaReason(*p, *os);
    useMaster_->setVisible(true);
    useMedia_->setVisible(true);
    useMaster_->setEnabled(hasMaster);
    useMaster_->setText(hasMaster ? tr("Use a copy of the pre-installed hard disk (ready to boot)")
                                  : tr("Pre-installed hard disk: none in the library"));
    useMedia_->setEnabled(mediaReason.isEmpty());
    useMedia_->setText(mediaReason.isEmpty() ? tr("Install it myself from its disks")
                                             : tr("Install from its disks: %1").arg(mediaReason));
    // Choosing for the user mustn't run this again (useMaster_'s toggled is connected here): the
    // nested run would add the source links, and this one add them a second time.
    const QSignalBlocker block(useMaster_);
    if (!useMaster_->isEnabled() && useMaster_->isChecked())
        useMedia_->setChecked(true);
    if (!useMedia_->isEnabled() && useMedia_->isChecked())
        useMaster_->setChecked(true);
    if (!useMaster_->isChecked() && !useMedia_->isChecked())
        (hasMaster ? useMaster_ : useMedia_)->setChecked(true);

    for (const auto &s : os->sources) {
        auto *b = new QPushButton(sourceLabel(s));
        b->setToolTip(s.url);
        b->setFlat(true);
        b->setStyleSheet(QStringLiteral("text-align: left; color: palette(link); text-decoration: underline;"));
        connect(b, &QPushButton::clicked, this, [url = s.url]() { QDesktopServices::openUrl(QUrl(url)); });
        sourceLinks_->addWidget(b);
    }
    refreshMedia();
    updateButtons();
}

bool
VMManagerPresetWizard::hasMedia(const PresetOs &os) const
{
    const auto found = library_.findMedia(os.id);
    return !found.floppies.isEmpty() || !found.cds.isEmpty();
}

void
VMManagerPresetWizard::refreshMedia()
{
    const auto *os = currentOs();
    if (!os)
        return;
    const auto found = library_.findMedia(os->id);
    QString    text  = tr("Media folder: %1").arg(QDir::toNativeSeparators(library_.mediaDir(os->id)));
    if (found.floppies.isEmpty() && found.cds.isEmpty())
        text += QStringLiteral("\n") + tr("No disk images yet. Download the OS (the links above open in your browser), "
                                         "then import the archive here. The machine can be created once its install "
                                         "disks are here.");
    else
        text += QStringLiteral("\n") + tr("Found %n floppy image(s)", nullptr, found.floppies.size())
             + QStringLiteral(", ") + tr("%n CD image(s).", nullptr, found.cds.size())
             + QStringLiteral(" ") + tr("They will be mounted in the new machine.");
    mediaText_->setText(text);
}

void
VMManagerPresetWizard::importArchive()
{
    const auto *os = currentOs();
    if (!os)
        return;
    const auto file = QFileDialog::getOpenFileName(this, tr("Import an archive or disk image"), library_.downloadsDir(os->id),
                                                   tr("Archives and disk images (*.7z *.zip *.rar *.img *.ima *.vfd *.iso *.cue);;All files (*)"));
    if (file.isEmpty())
        return;
    QString error;
    if (PresetLibrary::isArchive(file)) {
        const int n = PresetLibrary::importArchive(file, library_.mediaDir(os->id), &error);
        if (n < 0)
            QMessageBox::warning(this, tr("Import"), error);
        else if (n == 0)
            QMessageBox::information(this, tr("Import"), tr("The archive has no floppy or CD images."));
    } else {
        QDir().mkpath(library_.mediaDir(os->id));
        const auto to = QDir(library_.mediaDir(os->id)).filePath(QFileInfo(file).fileName());
        if (!QFile::copy(file, to))
            QMessageBox::warning(this, tr("Import"), tr("Can't copy %1 to %2.").arg(file, to));
    }
    refreshMedia();    updateButtons();
}

void
VMManagerPresetWizard::openMediaFolder()
{
    const auto *os = currentOs();
    if (!os)
        return;
    QDir().mkpath(library_.mediaDir(os->id));
    QDesktopServices::openUrl(QUrl::fromLocalFile(library_.mediaDir(os->id)));
}

// ---------------------------------------------------------------- name page

QWidget *
VMManagerPresetWizard::buildNamePage()
{
    auto *page = new QWidget;
    auto *form = new QFormLayout(page);
    name_      = new QLineEdit;
    display_   = new QLineEdit;
    nameError_ = new QLabel;
    nameError_->setStyleSheet(QStringLiteral("color: red;"));
    summary_ = new QLabel;
    summary_->setWordWrap(true);
    summary_->setTextFormat(Qt::RichText);
    form->addRow(tr("Folder name:"), name_);
    form->addRow(QString(), nameError_);
    form->addRow(tr("Display name:"), display_);
    form->addRow(summary_);
    connect(name_, &QLineEdit::textChanged, this, &VMManagerPresetWizard::updateButtons);
    return page;
}

void
VMManagerPresetWizard::setLibrary(const QString &path)
{
    if (QDir::cleanPath(path) != QDir::cleanPath(library_.root())) {
        library_ = PresetLibrary(path);
        const VMManagerConfig config(VMManagerConfig::ConfigType::General);
        config.setStringValue(QStringLiteral("preset_library"), path);
    }
    // Keep the chosen system selected while its "pre-installed" mark is redone.
    const auto *item = osList_->currentItem();
    const auto  keep = item ? item->data(RoleOs).toString() : QString();
    fillOses();
    refreshSetupCard();
    for (int i = 0; !keep.isEmpty() && i < osList_->count(); i++) {
        if (osList_->item(i)->data(RoleOs).toString() == keep && (osList_->item(i)->flags() & Qt::ItemIsEnabled)) {
            osList_->setCurrentRow(i);
            break;
        }
    }
}

void
VMManagerPresetWizard::chooseLibrary()
{
    const auto dir = QFileDialog::getExistingDirectory(this, tr("Preset library folder"), libraryPath_->text());
    if (dir.isEmpty())
        return;
    libraryPath_->setText(dir);
    emit libraryPath_->editingFinished();
}

// ---------------------------------------------------------------- navigation

const Preset *
VMManagerPresetWizard::currentPreset() const
{
    const auto *item = presetList_->currentItem();
    return item ? catalog_.preset(item->data(RolePreset).toString()) : nullptr;
}

const PresetOs *
VMManagerPresetWizard::currentOs() const
{
    const auto *item = osList_->currentItem();
    if (!item || item->data(RoleOs).toString() == NoOs)
        return nullptr;
    return catalog_.os(item->data(RoleOs).toString());
}

void
VMManagerPresetWizard::showPage(int page)
{
    pages_->setCurrentIndex(page);
    static const char *titles[] = { QT_TR_NOOP("Choose a computer"), QT_TR_NOOP("Choose an operating system"),
                                    QT_TR_NOOP("Name the machine") };
    title_->setText(tr(titles[page]));
    backBtn_->setEnabled(page > PageMachine);
    nextBtn_->setText(page == PageName ? tr("&Create") : tr("&Next >"));
    if (page == PageName) {
        const auto *p  = currentPreset();
        const auto *os = currentOs();
        if (name_->text().isEmpty()) {
            auto base = p->id + (os ? QStringLiteral("-") + os->id : QString());
            auto name = base;
            for (int i = 2; QDir(QString(vmm_path)).exists(name); i++)
                name = QStringLiteral("%1-%2").arg(base).arg(i);
            name_->setText(name);
            display_->setText(os ? QStringLiteral("%1 (%2)").arg(p->name, os->name) : p->name);
        }
        QString how;
        if (!os)
            how = tr("an empty %1 MB hard disk").arg(p->diskMb);
        else if (useMaster_->isChecked())
            how = tr("a copy of the pre-installed %1 disk; the library's copy is never changed").arg(os->name);
        else
            how = tr("an empty %1 MB hard disk, with the %2 install media mounted")
                      .arg(PresetCatalog::diskMbFor(*p, os))
                      .arg(os->name);
        summary_->setText(tr("<p>The <b>%1</b> gets %2. Change anything later in <b>Settings</b>.</p>")
                              .arg(p->name.toHtmlEscaped(), how.toHtmlEscaped()));
    }
    updateButtons();
}

void
VMManagerPresetWizard::updateButtons()
{
    bool ok = true;
    switch (pages_->currentIndex()) {
        case PageMachine:
            ok = currentPreset() && machineProblem(*currentPreset()).isEmpty();
            break;
        case PageOs:
            // Installing needs the install disks: without them the new machine has nothing to boot.
            ok = !currentOs() || (useMaster_->isChecked() && useMaster_->isEnabled())
                || (useMedia_->isChecked() && useMedia_->isEnabled() && hasMedia(*currentOs()));
            mediaBox_->setVisible(currentOs() && useMedia_->isChecked() && useMedia_->isEnabled());
            break;
        case PageName: {
            static const QRegularExpression valid(QStringLiteral("^[A-Za-z0-9 ._()-]+$"));
            const auto                      name = name_->text().trimmed();
            QString                         err;
            if (name.isEmpty() || !valid.match(name).hasMatch())
                err = tr("Use letters, digits, spaces and . _ ( ) - only.");
            else if (QDir(QString(vmm_path)).exists(name))
                err = tr("A machine folder with this name already exists.");
            nameError_->setText(err);
            ok = err.isEmpty();
            break;
        }
        default:
            break;
    }
    nextBtn_->setEnabled(ok);
}

void
VMManagerPresetWizard::back()
{
    if (pages_->currentIndex() > PageMachine)
        showPage(pages_->currentIndex() - 1);
}

void
VMManagerPresetWizard::next()
{
    if (!nextBtn_->isEnabled())
        return;
    switch (pages_->currentIndex()) {
        case PageMachine:
            fillOses();
            showPage(PageOs);
            break;
        case PageOs:
            showPage(PageName);
            break;
        case PageName:
            if (create())
                accept();
            break;
        default:
            break;
    }
}

bool
VMManagerPresetWizard::create()
{
    const auto *p   = currentPreset();
    const auto *os  = currentOs();
    QDir        dir = QDir(QString(vmm_path)).filePath(name_->text().trimmed());
    if (dir.exists()) {
        QMessageBox::critical(this, tr("Directory in use"), tr("The selected directory is already in use. Please select a different directory."));
        return false;
    }
    if (!QDir().mkpath(dir.path())) {
        QMessageBox::critical(this, tr("Create directory failed"), tr("Unable to create the directory for the new system"));
        return false;
    }
    QString error;
    bool    ok = true;
    if (os && useMaster_->isChecked()) {
        QApplication::setOverrideCursor(Qt::WaitCursor);
        ok = PresetLibrary::copyMaster(library_.masterDir(p->id, os->id), dir.path(), &error);
        QApplication::restoreOverrideCursor();
    } else {
        PresetCatalog::Media media;
        if (os) {
            const auto found    = library_.findMedia(os->id);
            const auto floppies = PresetLibrary::installSet(found.floppies, p->fdd.value(0));
            if (!floppies.isEmpty())
                media.floppy = floppies.first();
            if (floppies.size() > 1)
                // Relative to the machine's folder, as hdd_01_fn is, so the machine can be moved.
                media.playlist = QFileInfo(PresetLibrary::writePlaylist(floppies, dir.filePath(QStringLiteral("install.m3u")))).fileName();
            if (!found.cds.isEmpty())
                media.cdrom = found.cds.first();
        }
        const int  mb   = PresetCatalog::diskMbFor(*p, os);
        const auto geo  = PresetCatalog::geometryFor(*p, mb);
        QFile      disk(dir.filePath(QStringLiteral("disk.img")));
        // A sparse raw image of exactly cylinders x heads x sectors.
        ok = disk.open(QIODevice::WriteOnly) && disk.resize(static_cast<qint64>(geo.cylinders) * geo.heads * geo.sectors * 512);
        disk.close();
        if (!ok)
            error = tr("Can't create the hard disk image: %1").arg(disk.errorString());
        if (ok) {
            QFile cfg(dir.filePath(QStringLiteral(CONFIG_FILE)));
            ok = cfg.open(QIODevice::WriteOnly | QIODevice::Text)
                && cfg.write(PresetCatalog::configText(*p, QStringLiteral("disk.img"), media, mb).toUtf8()) >= 0;
            if (!ok)
                error = tr("Unable to open the configuration file at %1 for writing").arg(cfg.fileName());
        }
        if (ok)
            ok = PresetLibrary::copyNvr(PresetLibrary::presetCmosDir(p->id, mb), dir.path(), &error);
    }
    if (!ok) {
        QMessageBox::critical(this, tr("New machine"), error);
        dir.removeRecursively();
        return false;
    }
    createdConfig_ = dir.filePath(QStringLiteral(CONFIG_FILE));
    displayName_   = display_->text().trimmed();
    return true;
}
