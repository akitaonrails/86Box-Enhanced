/*
 * 86Box    A hypervisor and IBM PC system emulator that specializes in
 *          running old operating systems and software designed for IBM
 *          PC systems and compatibles from 1981 through fairly recent
 *          system designs based on the PCI bus.
 *
 *          This file is part of the 86Box distribution.
 *
 *          VM Manager wizard: build a new machine from a curated preset,
 *          with a compatible operating system, either copied from a
 *          pre-installed image or set up to install from its media.
 *
 * Authors: AkitaOnRails
 *
 *          Copyright 2026 AkitaOnRails
 */
#ifndef QT_VMMANAGER_PRESETWIZARD_HPP
#define QT_VMMANAGER_PRESETWIZARD_HPP

#include <QDialog>
#include <QHash>
#include <QPixmap>

#include "qt_presetcatalog.hpp"
#include "qt_presetlibrary.hpp"

class QComboBox;
class QFrame;
class QLabel;
class QLineEdit;
class QListWidget;
class QListWidgetItem;
class QPushButton;
class QRadioButton;
class QStackedWidget;
class QVBoxLayout;

class VMManagerPresetWizard final : public QDialog {
    Q_OBJECT

public:
    explicit VMManagerPresetWizard(QWidget *parent = nullptr);
    ~VMManagerPresetWizard() override;

    // After exec() returns Accepted: the new machine's 86box.cfg and its display name.
    QString createdConfig() const { return createdConfig_; }
    QString displayName() const { return displayName_; }

    // The catalog built into this binary (":/presets/catalog.json").
    static bool loadCatalog(PresetCatalog &catalog, QString *error);

    // Ask, then download and unpack the catalog's pinned ROM set, with a progress dialog.
    // True when the ROMs were installed.
    static bool downloadPinnedRoms(QWidget *parent);

protected:
    bool eventFilter(QObject *watched, QEvent *event) override;

private slots:
    void back();
    void next();
    void fillPresets();
    void presetChanged();
    void osChanged();
    void downloadRoms();
    void importArchive();
    void openMediaFolder();
    void chooseLibrary();
    void updateButtons();

private:
    enum Page { PageMachine, PageOs, PageName };

    QWidget *buildMachinePage();
    QWidget *buildOsPage();
    QWidget *buildNamePage();
    void     fillOses();
    void     showPage(int page);
    void     refreshMedia();
    void     setLibrary(const QString &path);
    void     showArt();
    void     refreshSetupCard();
    bool     libraryHasMasters() const;
    bool     hasMedia(const PresetOs &os) const;
    bool     create();

    const Preset   *currentPreset() const;
    const PresetOs *currentOs() const; // nullptr for "no operating system"
    QString         machineProblem(const Preset &p) const;
    static bool     romsMissing(const Preset &p);
    QPixmap         art(const Preset &p, const QSize &size);

    PresetCatalog          catalog_;
    PresetLibrary          library_;
    QHash<QString, QPixmap> artCache_;

    QStackedWidget *pages_    = nullptr;
    QLabel         *title_    = nullptr;
    QPushButton    *backBtn_  = nullptr;
    QPushButton    *nextBtn_  = nullptr;

    // Machine page
    QComboBox   *era_          = nullptr;
    QComboBox   *order_        = nullptr;
    QListWidget *presetList_   = nullptr;
    QLabel      *presetArt_    = nullptr;
    QLabel      *presetText_   = nullptr;
    QLabel      *romStatus_    = nullptr;
    QPushButton *romButton_    = nullptr;
    QFrame      *setupCard_    = nullptr;
    QLabel      *setupText_    = nullptr;
    QPushButton *setupRoms_    = nullptr;

    // OS page
    QListWidget  *osList_       = nullptr;
    QLabel       *osText_       = nullptr;
    QRadioButton *useMaster_    = nullptr;
    QRadioButton *useMedia_     = nullptr;
    QWidget      *mediaBox_     = nullptr;
    QVBoxLayout  *sourceLinks_  = nullptr;
    QLabel       *mediaText_    = nullptr;
    QLineEdit    *libraryPath_  = nullptr;
    QLabel       *libraryNote_  = nullptr;

    // Name page
    QLineEdit *name_        = nullptr;
    QLineEdit *display_     = nullptr;
    QLabel    *summary_     = nullptr;
    QLabel    *nameError_   = nullptr;

    QString                 createdConfig_;
    QString                 displayName_;
};

#endif
