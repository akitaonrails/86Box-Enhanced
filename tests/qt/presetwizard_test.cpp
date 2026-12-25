/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          Tests for the VM Manager preset wizard's catalog, library and
 *          ROM unpacking (no display, no emulator).
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#include <gtest/gtest.h>

#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QSet>
#include <QTemporaryDir>

#include <archive.h>
#include <archive_entry.h>

#include "qt_presetcatalog.hpp"
#include "qt_presetlibrary.hpp"
#include "qt_romdownloader.hpp"

#ifndef PRESET_CATALOG
#    error "PRESET_CATALOG must point at src/qt/presets/catalog.json"
#endif

static PresetCatalog
loadCatalog()
{
    QFile f(QStringLiteral(PRESET_CATALOG));
    EXPECT_TRUE(f.open(QIODevice::ReadOnly));
    PresetCatalog c;
    QString       err;
    EXPECT_TRUE(c.load(f.readAll(), &err)) << err.toStdString();
    return c;
}

TEST(PresetCatalog, LoadsTheShippedCatalog)
{
    const auto c = loadCatalog();
    ASSERT_FALSE(c.eras().isEmpty());
    EXPECT_TRUE(c.roms().url.startsWith(QLatin1String("https://github.com/86Box/roms/")));
    EXPECT_EQ(c.roms().sha256.size(), 64);
    const auto all = c.presets(QString(), PresetCatalog::Order::HighEndFirst);
    ASSERT_GT(all.size(), 50);
    const QDir presets = QFileInfo(QStringLiteral(PRESET_CATALOG)).absoluteDir();
    for (const auto *p : all) {
        SCOPED_TRACE(p->id.toStdString());
        EXPECT_FALSE(p->machine.isEmpty());
        EXPECT_GT(p->diskMb, 0);
        EXPECT_EQ(p->fdd.size(), 2);
        EXPECT_TRUE(presets.exists(p->art)) << "missing artwork " << p->art.toStdString();
        // Every offered OS must be allowed by the hardware rules.
        for (const auto &id : p->os) {
            const auto *os = c.os(id);
            ASSERT_NE(os, nullptr);
            EXPECT_EQ(PresetCatalog::blockedReason(*p, *os), QString()) << id.toStdString();
        }
        // The template has a hard disk to fill in.
        bool disk = false;
        for (const auto &s : p->config)
            for (const auto &kv : s.second)
                disk |= kv.first == QLatin1String("hdd_01_fn") && kv.second == QLatin1String("@DISK@");
        EXPECT_TRUE(disk);
    }
}

TEST(PresetCatalog, RejectsBadDocuments)
{
    PresetCatalog c;
    QString       err;
    EXPECT_FALSE(c.load("not json", &err));
    EXPECT_FALSE(c.load(R"({"version": 1})", &err));
    EXPECT_FALSE(c.load(R"({"version": 2, "systems": [],
        "presets": [{"id": "x", "machine": "ibmpc", "config": [["Machine", []]], "os": ["nope"]}]})", &err));
    EXPECT_TRUE(err.contains(QLatin1String("nope")));
}

TEST(PresetCatalog, BothOrders)
{
    const auto c = loadCatalog();
    for (const auto &era : c.eras()) {
        const auto high = c.presets(era.id, PresetCatalog::Order::HighEndFirst);
        const auto pop  = c.presets(era.id, PresetCatalog::Order::PopularFirst);
        ASSERT_EQ(high.size(), pop.size());
        for (int i = 1; i < high.size(); i++) {
            EXPECT_LE(qMakePair(high[i - 1]->tier, high[i - 1]->pop), qMakePair(high[i]->tier, high[i]->pop));
            EXPECT_LE(qMakePair(pop[i - 1]->pop, pop[i - 1]->tier), qMakePair(pop[i]->pop, pop[i]->tier));
            EXPECT_EQ(high[i]->era, era.id);
        }
    }
}

static Preset
xt()
{
    Preset p;
    p.id        = QStringLiteral("xt");
    p.machine   = QStringLiteral("ibmxt86");
    p.cpuFamily = QStringLiteral("8088");
    p.cpuSpeed  = 4772728;
    p.cpuTier   = 0;
    p.ramKb     = 640;
    p.diskMb    = 40;
    p.fdd       = { QStringLiteral("525_2dd"), QStringLiteral("525_2dd") };
    p.config    = { { QStringLiteral("Hard disks"),
                      { { QStringLiteral("hdd_01_parameters"), QStringLiteral("63, 16, 81, 0, ide") },
                        { QStringLiteral("hdd_01_fn"), QStringLiteral("@DISK@") } } },
                    { QStringLiteral("Floppy and CD-ROM drives"),
                      { { QStringLiteral("fdd_01_type"), QStringLiteral("525_2dd") } } } };
    return p;
}

TEST(PresetCatalog, BlockedReasons)
{
    auto     p = xt();
    PresetOs win95;
    win95.cpuTier = 2;
    win95.ramKb   = 4096;
    EXPECT_NE(PresetCatalog::blockedReason(p, win95), QString());
    PresetOs dos;
    dos.ramKb = 256;
    EXPECT_EQ(PresetCatalog::blockedReason(p, dos), QString());
    dos.avoidMachines = { QStringLiteral("ibmxt86") };
    EXPECT_NE(PresetCatalog::blockedReason(p, dos), QString());
    dos.avoidMachines.clear();
    dos.avoidCpus = { QStringLiteral("8088>=4") };
    EXPECT_NE(PresetCatalog::blockedReason(p, dos), QString());
    dos.avoidCpus = { QStringLiteral("8088>=8") };
    EXPECT_EQ(PresetCatalog::blockedReason(p, dos), QString());
    dos.videoOnly = { QStringLiteral("mda") };
    p.video       = QStringLiteral("cga");
    EXPECT_NE(PresetCatalog::blockedReason(p, dos), QString());
}

TEST(PresetCatalog, MediaReasons)
{
    const auto p = xt();
    PresetOs   os;
    os.media = QStringLiteral("525_2dd");
    EXPECT_EQ(PresetCatalog::mediaReason(p, os), QString());
    os.media = QStringLiteral("525_1dd");
    EXPECT_EQ(PresetCatalog::mediaReason(p, os), QString());
    os.media = QStringLiteral("35_2hd");
    EXPECT_NE(PresetCatalog::mediaReason(p, os), QString());
    os.media = QStringLiteral("cd");
    EXPECT_NE(PresetCatalog::mediaReason(p, os), QString());

    EXPECT_TRUE(PresetCatalog::driveReads(QStringLiteral("525_2hd"), QStringLiteral("525_2dd")));
    EXPECT_TRUE(PresetCatalog::driveReads(QStringLiteral("35_2hd"), QStringLiteral("35_2dd")));
    EXPECT_FALSE(PresetCatalog::driveReads(QStringLiteral("35_2dd"), QStringLiteral("35_2hd")));
    EXPECT_FALSE(PresetCatalog::driveReads(QStringLiteral("525_2dd"), QStringLiteral("525_2hd")));
}

TEST(PresetCatalog, GeometryMatchesTheBuilder)
{
    // lib/machine.py:chs_for: 16 heads, 63 sectors.
    const auto g = PresetCatalog::geometryFor(500);
    EXPECT_EQ(g.cylinders, 1015);
    EXPECT_EQ(g.heads, 16);
    EXPECT_EQ(g.sectors, 63);
    EXPECT_EQ(PresetCatalog::geometryFor(40).cylinders, 81);
    EXPECT_EQ(PresetCatalog::geometryFor(100000).cylinders, 16383);
}

TEST(PresetCatalog, StorageTextDescribesTheNewMachine)
{
    PresetCatalog catalog;
    QFile         f(QStringLiteral(":/presets/catalog.json"));
    ASSERT_TRUE(f.open(QIODevice::ReadOnly));
    ASSERT_TRUE(catalog.load(f.readAll()));
    // The drives the Wizard writes, not the original PC's (an XT's 20 MB, a P2B-LS's 17 GB).
    EXPECT_EQ(PresetCatalog::storageText(*catalog.preset(QStringLiteral("ibm-pc-xt"))),
              QStringLiteral("40 MB IDE hard disk, 5.25\" 360 KB + 3.5\" 720 KB floppies"));
    EXPECT_EQ(PresetCatalog::storageText(*catalog.preset(QStringLiteral("pii-450-voodoo2-sli"))),
              QStringLiteral("4 GB IDE hard disk, CD-ROM, 3.5\" 1.44 MB + 5.25\" 1.2 MB floppies"));
    EXPECT_EQ(PresetCatalog::storageText(*catalog.preset(QStringLiteral("ibm-ps2-model-50"))),
              QStringLiteral("100 MB ESDI hard disk, CD-ROM, 3.5\" 1.44 MB + 3.5\" 1.44 MB floppies"));
}

TEST(PresetCatalog, ConfigText)
{
    const auto           p = xt();
    PresetCatalog::Media m;
    m.floppy       = QStringLiteral("Install.img");
    m.playlist     = QStringLiteral("install.m3u");
    m.cdrom        = QStringLiteral("os.iso"); // no CD-ROM drive: dropped
    const auto cfg = PresetCatalog::configText(p, QStringLiteral("disk.img"), m, 20);
    EXPECT_FALSE(cfg.contains(QLatin1String("@DISK@")));
    EXPECT_TRUE(cfg.contains(QLatin1String("hdd_01_fn = disk.img\n")));
    EXPECT_TRUE(cfg.contains(QLatin1String("hdd_01_parameters = 63, 16, 40, 0, ide\n")));
    // 86Box can't mount a playlist from fdd_01_fn: the image goes there, the playlist in its own key.
    EXPECT_TRUE(cfg.contains(QLatin1String("fdd_01_fn = Install.img\nfdd_01_playlist = install.m3u\nfdd_01_playlist_index = 0\n")));
    EXPECT_FALSE(cfg.contains(QLatin1String("cdrom_01_image_path")));
    EXPECT_TRUE(cfg.startsWith(QLatin1String("[Hard disks]\n")));

    PresetOs os2;
    os2.maxHddMb = 504;
    auto big     = p;
    big.diskMb   = 2000;
    EXPECT_EQ(PresetCatalog::diskMbFor(big, &os2), 504);
    EXPECT_EQ(PresetCatalog::diskMbFor(big, nullptr), 2000);

    // An XTA disk keeps its drive type's geometry (the catalog's disk_chs) at any size.
    auto xta                    = p;
    xta.diskMb                  = 20;
    xta.fixedGeometry.cylinders = 615;
    xta.fixedGeometry.heads     = 4;
    xta.fixedGeometry.sectors   = 17;
    EXPECT_EQ(PresetCatalog::diskMbFor(xta, &os2), 20);
    EXPECT_TRUE(PresetCatalog::configText(xta, QStringLiteral("disk.img"), m, 100)
                    .contains(QLatin1String("hdd_01_parameters = 17, 4, 615, 0, ide\n")));
}

static void
writeImage(const QString &path, qint64 size)
{
    QDir().mkpath(QFileInfo(path).absolutePath());
    QFile f(path);
    ASSERT_TRUE(f.open(QIODevice::WriteOnly));
    ASSERT_TRUE(f.resize(size));
}

TEST(PresetLibrary, InstallSetPutsTheBootDiskFirst)
{
    QTemporaryDir tmp;
    QStringList   os2;
    for (const auto *n : { "Disk01.img", "Disk02.img", "Driver1.img", "Fonts.img", "Install.img" }) {
        os2 << tmp.filePath(QStringLiteral("os2/%1").arg(QLatin1String(n)));
        writeImage(os2.last(), 1474560);
    }
    const auto set = PresetLibrary::installSet(os2, QStringLiteral("35_2hd"));
    ASSERT_EQ(set.size(), 5);
    EXPECT_EQ(QFileInfo(set[0]).fileName(), QStringLiteral("Install.img"));
    EXPECT_EQ(QFileInfo(set[1]).fileName(), QStringLiteral("Disk01.img"));
    EXPECT_EQ(QFileInfo(set[4]).fileName(), QStringLiteral("Fonts.img"));

    // NeXTSTEP: "Addl" sorts before "Boot".
    const QStringList next = { tmp.filePath(QStringLiteral("next/3.3_Addl_Drivers.img")),
                               tmp.filePath(QStringLiteral("next/3.3_Boot_Disk.img")) };
    for (const auto &f : next)
        writeImage(f, 1474560);
    EXPECT_EQ(QFileInfo(PresetLibrary::installSet(next, QString()).first()).fileName(), QStringLiteral("3.3_Boot_Disk.img"));
}

TEST(PresetLibrary, InstallSetPicksTheSetTheDriveTakes)
{
    // FreeDOS ships its disks three times: 1.2 MB, 1.44 MB and 720 KB.
    QTemporaryDir tmp;
    QStringList   all;
    const QPair<const char *, qint64> sets[] = { { "120m", 1228800 }, { "144m", 1474560 }, { "720k", 737280 } };
    for (const auto &s : sets) {
        for (const auto *n : { "x86BOOT.img", "x86DSK01.img" }) {
            all << tmp.filePath(QStringLiteral("%1/%2").arg(QLatin1String(s.first), QLatin1String(n)));
            writeImage(all.last(), s.second);
        }
    }
    const auto dirOf = [](const QStringList &set) { return QFileInfo(set.first()).dir().dirName(); };
    EXPECT_EQ(dirOf(PresetLibrary::installSet(all, QStringLiteral("35_2hd"))), QStringLiteral("144m"));
    EXPECT_EQ(dirOf(PresetLibrary::installSet(all, QStringLiteral("525_2hd"))), QStringLiteral("120m"));
    EXPECT_EQ(dirOf(PresetLibrary::installSet(all, QStringLiteral("35_2dd"))), QStringLiteral("720k"));
    const auto set = PresetLibrary::installSet(all, QStringLiteral("35_2hd"));
    EXPECT_EQ(set.size(), 2);
    EXPECT_EQ(QFileInfo(set.first()).fileName(), QStringLiteral("x86BOOT.img"));
}

TEST(PresetLibrary, SparseCopyKeepsTheData)
{
    QTemporaryDir tmp;
    const auto    src = tmp.filePath(QStringLiteral("a.img"));
    {
        QFile f(src);
        ASSERT_TRUE(f.open(QIODevice::WriteOnly));
        f.write("boot");
        f.seek(3 * 1024 * 1024 + 17);
        f.write("middle");
        f.resize(8 * 1024 * 1024); // trailing hole
    }
    const auto dst = tmp.filePath(QStringLiteral("b.img"));
    QString    err;
    ASSERT_TRUE(PresetLibrary::copySparse(src, dst, &err)) << err.toStdString();
    QFile a(src), b(dst);
    ASSERT_TRUE(a.open(QIODevice::ReadOnly));
    ASSERT_TRUE(b.open(QIODevice::ReadOnly));
    EXPECT_EQ(b.size(), 8 * 1024 * 1024);
    EXPECT_EQ(a.readAll(), b.readAll());
}

TEST(PresetLibrary, MastersAreCopiedNotUsed)
{
    QTemporaryDir tmp;
    PresetLibrary lib(tmp.path());
    EXPECT_EQ(lib.masterDir(QStringLiteral("pc"), QStringLiteral("dos")), QString());
    const QDir master(tmp.filePath(QStringLiteral("images/hdd/pc/dos")));
    ASSERT_TRUE(master.mkpath(QStringLiteral("nvr")));
    QFile(master.filePath(QStringLiteral("86box.cfg"))).open(QIODevice::WriteOnly);
    {
        QFile d(master.filePath(QStringLiteral("disk.img")));
        d.open(QIODevice::WriteOnly);
        d.write("MBR");
        QFile n(master.filePath(QStringLiteral("nvr/pc.nvr")));
        n.open(QIODevice::WriteOnly);
        n.write("cmos");
    }
    // Masters are read-only on disk; copying must still work.
    QFile::setPermissions(master.filePath(QStringLiteral("disk.img")), QFileDevice::ReadOwner);
    ASSERT_EQ(lib.masterDir(QStringLiteral("pc"), QStringLiteral("dos")), master.path());

    const auto dest = tmp.filePath(QStringLiteral("vms/new"));
    QString    err;
    ASSERT_TRUE(PresetLibrary::copyMaster(master.path(), dest, &err)) << err.toStdString();
    QFile copy(QDir(dest).filePath(QStringLiteral("disk.img")));
    ASSERT_TRUE(copy.open(QIODevice::ReadWrite)) << "the copy must be writable";
    copy.write("XX");
    copy.close();
    QFile orig(master.filePath(QStringLiteral("disk.img")));
    ASSERT_TRUE(orig.open(QIODevice::ReadOnly));
    EXPECT_EQ(orig.readAll(), QByteArray("MBR"));
    EXPECT_TRUE(QFile::exists(QDir(dest).filePath(QStringLiteral("nvr/pc.nvr"))));
}

TEST(PresetLibrary, MachineConfigDropsUuidAndBuildMedia)
{
    const auto cfg = PresetLibrary::machineConfig(QStringLiteral(
        "[Hard disks]\nhdd_01_fn = disk.img\n"
        "[Floppy and CD-ROM drives]\ncdrom_01_image_path = /nas/media/win98se/cd.iso\ncdrom_01_speed = 24\n"
        "fdd_01_fn = /nas/media/boot.img\nfdd_01_image_history_01 = wp:///nas/media/boot.img\nfdd_01_type = 35_2hd\n"
        "[General]\nuuid = 81245b08-6945-54ae-b825-f5ce4064ef72\nvid_renderer = qt_software\n"));
    EXPECT_TRUE(cfg.contains(QStringLiteral("hdd_01_fn = disk.img")));
    EXPECT_TRUE(cfg.contains(QStringLiteral("cdrom_01_speed = 24")));
    EXPECT_TRUE(cfg.contains(QStringLiteral("fdd_01_type = 35_2hd")));
    EXPECT_TRUE(cfg.contains(QStringLiteral("vid_renderer = qt_software")));
    EXPECT_FALSE(cfg.contains(QStringLiteral("uuid")));
    EXPECT_FALSE(cfg.contains(QStringLiteral("/nas/")));
}

TEST(PresetLibrary, CmosCopiesAreWritable)
{
    QTemporaryDir tmp;
    const QDir    src(tmp.filePath(QStringLiteral("res")));
    ASSERT_TRUE(src.mkpath(QStringLiteral(".")));
    {
        QFile n(src.filePath(QStringLiteral("bx6.nvr")));
        ASSERT_TRUE(n.open(QIODevice::WriteOnly));
        n.write("cmos");
    }
    // Resources (and masters) are read-only; 86Box rewrites the CMOS when it exits.
    QFile::setPermissions(src.filePath(QStringLiteral("bx6.nvr")), QFileDevice::ReadOwner);
    const auto dest = tmp.filePath(QStringLiteral("vm"));
    QString    err;
    ASSERT_TRUE(PresetLibrary::copyNvr(src.path(), dest, &err)) << err.toStdString();
    QFile copy(QDir(dest).filePath(QStringLiteral("nvr/bx6.nvr")));
    EXPECT_TRUE(copy.open(QIODevice::ReadWrite));
    // No CMOS for a preset is not an error: 86Box makes a blank one.
    EXPECT_TRUE(PresetLibrary::copyNvr(tmp.filePath(QStringLiteral("missing")), dest, &err));
    EXPECT_EQ(PresetLibrary::presetCmosDir(QStringLiteral("celeron-300a"), 504),
              QStringLiteral(":/presets/nvr/celeron-300a/504"));
}

TEST(PresetLibrary, CopiesTheShippedCmosAndFlash)
{
    // From the compiled-in resources, as the Wizard does for a preset with a blank disk: the
    // SE440BX-2 keeps its settings in both its CMOS and its flash.
    QTemporaryDir tmp;
    QString       err;
    ASSERT_TRUE(PresetLibrary::copyNvr(PresetLibrary::presetCmosDir(QStringLiteral("gateway-g6-450"), 4000), tmp.path(), &err))
        << err.toStdString();
    const QDir nvr(tmp.filePath(QStringLiteral("nvr")));
    EXPECT_TRUE(nvr.exists(QStringLiteral("se440bx2.nvr")));
    EXPECT_TRUE(nvr.exists(QStringLiteral("se440bx2.bin")));
    QFile bin(nvr.filePath(QStringLiteral("se440bx2.bin")));
    EXPECT_TRUE(bin.open(QIODevice::ReadWrite));
}

TEST(PresetCatalog, ShippedCmosMatchesTheDiskSizes)
{
    // presets/nvr/<preset>/<MB>/ holds the CMOS set up for a blank disk of MB; the Wizard picks
    // the folder by diskMbFor(), so a folder for any other size would never be used.
    const auto c   = loadCatalog();
    const QDir nvr = QDir(QFileInfo(QStringLiteral(PRESET_CATALOG)).absolutePath() + QStringLiteral("/nvr"));
    if (!nvr.exists())
        GTEST_SKIP() << "no presets/nvr folder";
    int checked = 0;
    for (const auto &id : nvr.entryList(QDir::Dirs | QDir::NoDotAndDotDot)) {
        SCOPED_TRACE(id.toStdString());
        const Preset *p = nullptr;
        for (const auto *q : c.presets(QString(), PresetCatalog::Order::HighEndFirst))
            if (q->id == id)
                p = q;
        ASSERT_NE(p, nullptr) << "CMOS for a preset that isn't in the catalog";
        QSet<int> sizes { PresetCatalog::diskMbFor(*p, nullptr) };
        for (const auto &os : p->os)
            sizes.insert(PresetCatalog::diskMbFor(*p, c.os(os)));
        for (const auto &mb : QDir(nvr.filePath(id)).entryList(QDir::Dirs | QDir::NoDotAndDotDot)) {
            EXPECT_TRUE(sizes.contains(mb.toInt())) << mb.toStdString() << " MB is not a size the Wizard makes";
            const auto files = QDir(nvr.filePath(id + QLatin1Char('/') + mb)).entryInfoList(QDir::Files);
            ASSERT_FALSE(files.isEmpty());
            for (const auto &f : files) {
                const auto name = f.fileName().toStdString();
                EXPECT_GE(f.size(), 16) << name;
                if (f.fileName().endsWith(QLatin1String(".bin"))) {
                    // Flash: only the blocks the BIOS keeps its settings in (the Intel data
                    // blocks, 8 or 16 KB, or blank leading 64 KB blocks), never the BIOS itself,
                    // which fills the rest of a 128 KB to 2 MB chip.
                    EXPECT_TRUE(f.size() == 8192 || f.size() == 16384 || (f.size() % 65536 == 0 && f.size() <= 131072)) << name;
                } else {
                    // CMOS, extended NVRAM and EEPROMs: at most a few hundred bytes, but the
                    // PS/2 Models 70 and 80 keep their setup in an 8 KB secondary NVRAM
                    // (src/nvr_ps2.c, <machine>_sec.nvr).
                    EXPECT_TRUE(f.fileName().endsWith(QLatin1String(".nvr"))) << name;
                    EXPECT_LE(f.size(), 8192) << name;
                }
            }
            ++checked;
        }
    }
    EXPECT_GT(checked, 0);
}

static void
writeTar(const QString &path, const QList<QPair<QByteArray, QByteArray>> &files, bool gzip)
{
    struct archive *a = archive_write_new();
    archive_write_set_format_pax_restricted(a);
    if (gzip)
        archive_write_add_filter_gzip(a);
    ASSERT_EQ(archive_write_open_filename(a, QFile::encodeName(path).constData()), ARCHIVE_OK);
    for (const auto &f : files) {
        struct archive_entry *e = archive_entry_new();
        archive_entry_set_pathname(e, f.first.constData());
        archive_entry_set_size(e, f.second.size());
        archive_entry_set_filetype(e, AE_IFREG);
        archive_entry_set_perm(e, 0644);
        archive_write_header(a, e);
        archive_write_data(a, f.second.constData(), f.second.size());
        archive_entry_free(e);
    }
    archive_write_close(a);
    archive_write_free(a);
}

TEST(PresetLibrary, ImportArchiveKeepsOnlyImagesAndNames)
{
    QTemporaryDir tmp;
    const auto    tar = tmp.filePath(QStringLiteral("os.tar"));
    writeTar(tar, { { "Disk set/Disk 10.img", "ten" }, { "Disk set/Disk 2.img", "two" },
                    { "readme.txt", "x" }, { "../../evil.img", "evil" }, { "cd/os.iso", "iso" } },
             false);
    const auto media = tmp.filePath(QStringLiteral("media/os"));
    QString    err;
    EXPECT_EQ(PresetLibrary::importArchive(tar, media, &err), 4) << err.toStdString();
    EXPECT_FALSE(QFile::exists(tmp.filePath(QStringLiteral("evil.img"))));
    EXPECT_TRUE(QFile::exists(QDir(media).filePath(QStringLiteral("evil.img"))));
    EXPECT_FALSE(QFile::exists(QDir(media).filePath(QStringLiteral("readme.txt"))));

    QFile::remove(QDir(media).filePath(QStringLiteral("evil.img")));
    const auto found = PresetLibrary::findMediaIn(media);
    ASSERT_EQ(found.floppies.size(), 2);
    EXPECT_TRUE(found.floppies[0].endsWith(QLatin1String("Disk 2.img")));
    EXPECT_TRUE(found.floppies[1].endsWith(QLatin1String("Disk 10.img")));
    ASSERT_EQ(found.cds.size(), 1);

    QDir().mkpath(tmp.filePath(QStringLiteral("vm")));
    const auto m3u = PresetLibrary::writePlaylist(found.floppies, tmp.filePath(QStringLiteral("vm/install.m3u")));
    ASSERT_FALSE(m3u.isEmpty());
    QFile f(m3u);
    ASSERT_TRUE(f.open(QIODevice::ReadOnly));
    EXPECT_EQ(f.readAll(), QByteArray("../media/os/Disk 2.img\n../media/os/Disk 10.img\n"));
}

TEST(RomDownloader, UnpackDropsTheTopFolderAndStaysInside)
{
    QTemporaryDir tmp;
    const auto    tgz = tmp.filePath(QStringLiteral("roms.tar.gz"));
    writeTar(tgz, { { "roms-abc/machines/ibmpc/BIOS.ROM", "rom" }, { "roms-abc/README.md", "readme" },
                    { "roms-abc/../../escape.rom", "bad" }, { "toplevel.rom", "no folder" } },
             true);
    const auto dest = tmp.filePath(QStringLiteral("roms"));
    QString    err;
    EXPECT_EQ(RomDownloader::unpack(tgz, dest, &err), 2) << err.toStdString();
    EXPECT_TRUE(QFile::exists(QDir(dest).filePath(QStringLiteral("machines/ibmpc/BIOS.ROM"))));
    EXPECT_TRUE(QFile::exists(QDir(dest).filePath(QStringLiteral("README.md"))));
    EXPECT_FALSE(QFile::exists(tmp.filePath(QStringLiteral("escape.rom"))));
    EXPECT_FALSE(QFile::exists(QDir(dest).filePath(QStringLiteral("toplevel.rom"))));
    EXPECT_EQ(RomDownloader::installedVersion(dest), QString());
}

// Opt-in: PRESET_ROMS_ARCHIVE=<the pinned roms .tar.gz> checks the real archive unpacks as 86Box
// expects (roms/machines/..., no top folder).
TEST(RomDownloader, UnpacksTheRealArchive)
{
    const auto archive = qEnvironmentVariable("PRESET_ROMS_ARCHIVE");
    if (archive.isEmpty())
        GTEST_SKIP() << "set PRESET_ROMS_ARCHIVE to run";
    QTemporaryDir tmp;
    QString       err;
    const int     n = RomDownloader::unpack(archive, tmp.path(), &err);
    ASSERT_GT(n, 1000) << err.toStdString();
    EXPECT_TRUE(QDir(tmp.filePath(QStringLiteral("machines"))).exists());
    EXPECT_TRUE(QDir(tmp.filePath(QStringLiteral("video"))).exists());
}
