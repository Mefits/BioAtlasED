import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import BioAtlas 1.0

Item {
    id: page
    property real s: bridge.scale / 100
    property bool ru: bridge.locale === "ru"
    property var u: bridge.ui
    property bool narrow: width / s < 1290
    property bool veryNarrow: width / s < 1090
    property bool speciesExpanded: false
    property bool otherSpeciesExpanded: false
    // Four priority species are the default; the whole filter starts collapsed.
    function primarySpecies(bit) { return bit === 1 || bit === 8 || bit === 1024 || bit === 2048 }
    property string hoverName: ""
    property string mapReadout: "X / Z"
    property real radialLimit: Math.min(u.fullRadius, Math.max(1000, Math.ceil(u.bounds[1] / 1000) * 1000))
    function t(a,b) { return ru ? a : b }
    function coordinate(value) { var v = Number(value); return (v >= 0 ? "+" : "") + v.toFixed(1) }
    function num(value) { return Number(value || 0).toLocaleString(ru ? Qt.locale("ru_RU") : Qt.locale("en_US"), 'f', 0) }
    function setOneBound(i, v) {
        var n = Number(v)
        if (!isFinite(n)) return
        var b = u.bounds
        var lo = i === 0 ? n : b[0]
        var hi = i === 1 ? n : b[1]
        radialLimit = Math.max(radialLimit, hi)
        bridge.setBounds(lo, hi, b[2], b[3])
    }
    function setHeightBound(i, v) {
        var n = Number(v)
        if (!isFinite(n)) return
        var b = u.bounds
        bridge.setBounds(b[0], b[1], i === 0 ? n : b[2], i === 1 ? n : b[3])
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16 * page.s
        spacing: 12 * page.s

        RowLayout {
            Layout.fillWidth: true; Layout.preferredHeight: 44 * page.s; spacing: 8 * page.s
            Text {
                text: page.t("Найти район для экспедиции", "Find a survey area")
                font.pixelSize: 24 * page.s; font.weight: Font.DemiBold; color: "#edf2f4"
                elide: Text.ElideRight; Layout.fillWidth: true; Layout.minimumWidth: 0
            }
            DarkButton {
                objectName: "downloadAtlasData"
                text: page.t("Загрузить данные", "Download data")
                selected: !page.u.atlasDataReady; uiScale: page.s
                visible: !page.u.atlasDataReady
                enabled: !page.u.progress.busy; onClicked: bridge.download(false)
            }
            DarkButton {
                objectName: "refreshAtlasData"
                text: page.t("Обновить данные", "Refresh data"); uiScale: page.s
                visible: page.u.atlasDataReady
                enabled: !page.u.progress.busy; onClicked: bridge.download(true)
            }
            DarkButton {
                visible: page.u.progress.busy; text: page.t("Стоп", "Stop")
                uiScale: page.s; onClicked: bridge.cancel()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12 * page.s

            Rectangle {
                Layout.preferredWidth: (page.veryNarrow ? 238 : 280) * page.s
                Layout.fillHeight: true
                color: "#181e25"; border.color: "#303a44"
                radius: 4 * page.s; clip: true
                ScrollView {
                    id: filterView
                    anchors.fill: parent
                    contentWidth: availableWidth
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ColumnLayout {
                        x: 12 * page.s; y: 16 * page.s
                        width: Math.max(0, filterView.availableWidth - 24 * page.s)
                        spacing: 12 * page.s
                        Text {
                            text: page.t("Целевые виды", "Target species")
                            font.bold: true; font.pixelSize: 12 * page.s
                            color: "#dce6ec"
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Caption {
                                text: page.t("Выбрано видов: ", "Species selected: ") + (page.u.mask.toString(2).split("1").length - 1)
                                uiScale: page.s; Layout.fillWidth: true
                            }
                            DarkButton {
                                text: page.speciesExpanded ? page.t("Свернуть", "Collapse") : page.t("Выбрать виды", "Choose species")
                                uiScale: page.s
                                onClicked: page.speciesExpanded = !page.speciesExpanded
                            }
                        }
                        Repeater {
                            model: bridge.species
                            Check {
                                required property var modelData
                                visible: page.speciesExpanded && page.primarySpecies(modelData.bit)
                                Layout.fillWidth: true
                                uiScale: page.s
                                text: modelData.name
                                checked: modelData.checked
                                onToggled: bridge.target(modelData.bit, checked)
                            }
                        }
                        DarkButton {
                            visible: page.speciesExpanded
                            Layout.fillWidth: true
                            text: page.otherSpeciesExpanded ? page.t("Скрыть дополнительные виды", "Hide additional species") : page.t("Дополнительные виды", "Additional species")
                            uiScale: page.s
                            onClicked: page.otherSpeciesExpanded = !page.otherSpeciesExpanded
                        }
                        Repeater {
                            model: bridge.species
                            Check {
                                required property var modelData
                                visible: page.speciesExpanded && page.otherSpeciesExpanded && !page.primarySpecies(modelData.bit)
                                Layout.leftMargin: 12 * page.s
                                Layout.fillWidth: true
                                uiScale: page.s
                                text: modelData.name
                                checked: modelData.checked
                                onToggled: bridge.target(modelData.bit, checked)
                            }
                        }
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#34414d"; Layout.topMargin: 4 * page.s }
                        Text {
                            text: page.t("Фильтры карты", "Map filters")
                            color: "#dce6ec"; font.pixelSize: 12 * page.s
                            font.bold: true; font.letterSpacing: 0.6 * page.s
                        }
                        Caption { text: page.t("Минимум планет в системе", "Minimum planets per system"); uiScale: page.s }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 4 * page.s
                            Repeater {
                                model: [1,2,3,4]
                                DarkButton {
                                    required property int modelData
                                    Layout.fillWidth: true; uiScale: page.s
                                    text: modelData + "+"
                                    selected: page.u.minPlanets === modelData
                                    onClicked: bridge.option("minPlanets", modelData)
                                }
                            }
                        }
                        Caption { text: page.t("Размер ячейки, св. лет", "Map cell size, ly"); uiScale: page.s; Layout.topMargin: 3 * page.s }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 4 * page.s
                            Repeater {
                                model: [500,250,100]
                                DarkButton {
                                    required property int modelData
                                    Layout.fillWidth: true; uiScale: page.s
                                    text: String(modelData)
                                    selected: page.u.grid === modelData
                                    onClicked: bridge.option("grid", modelData)
                                }
                            }
                        }
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#34414d"; Layout.topMargin: 4 * page.s }
                        Text {
                            text: page.t("Область поиска", "Search area")
                            color: "#dce6ec"; font.pixelSize: 12 * page.s
                            font.bold: true; font.letterSpacing: 0.6 * page.s
                        }
                        Caption { text: page.t("Центр загрузки данных", "Download origin"); uiScale: page.s }
                        Select {
                            Layout.fillWidth: true; uiScale: page.s
                            model: ["Sol", "Colonia", page.t("Корабль", "Ship")]
                            currentIndex: page.u.origin === "Sol" ? 0 : page.u.origin === "Colonia" ? 1 : 2
                            onActivated: bridge.option("origin", ["Sol", "Colonia", "Корабль"][currentIndex])
                        }
                        Caption { text: page.t("Радиус загрузки, св. лет", "Download radius, ly"); uiScale: page.s }
                        Select {
                            id: downloadRadius
                            Layout.fillWidth: true; uiScale: page.s
                            model: ["1000", "2000", "3000", "5000", "10000", "15000", "20000", "25000", "50000", page.t("Всё", "All")]
                            editable: true
                            property bool editing: false
                            property string draft: ""
                            Binding on editText {
                                when: !downloadRadius.editing
                                value: page.u.radius === "Всё" ? page.t("Всё", "All") : page.u.radius
                                restoreMode: Binding.RestoreNone
                            }
                            onActiveFocusChanged: {
                                if (activeFocus) { editing = true; draft = editText }
                                else if (editing) { bridge.option("radius", draft); editing = false }
                            }
                            onEditTextChanged: if (editing) draft = editText
                            onActivated: bridge.option("radius", currentText)
                            onAccepted: bridge.option("radius", editText)
                        }
                        Caption { text: page.t("Расстояние от центра, св. лет", "Distance from center, ly"); uiScale: page.s }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8 * page.s
                            Repeater {
                                model: [0,1]
                                TextField {
                                    required property int modelData
                                    objectName: "radialValue" + modelData
                                    Layout.fillWidth: true; Layout.minimumWidth: 0
                                    implicitHeight: 30 * page.s
                                    font.pixelSize: 13 * page.s; color: "#edf2f4"
                                    text: page.u.bounds[modelData].toFixed(0)
                                    selectByMouse: true
                                    validator: DoubleValidator { bottom: 0; top: page.u.fullRadius; decimals: 0 }
                                    background: Rectangle { color: "#101820"; border.color: parent.activeFocus ? "#f5ba63" : "#394650" }
                                    onEditingFinished: page.setOneBound(modelData, text)
                                }
                            }
                        }
                        DualRange {
                            id: radial
                            Layout.fillWidth: true
                            from: 0; to: page.radialLimit
                            stepSize: page.radialLimit <= 5000 ? 10 : 100
                            first.value: page.u.bounds[0]
                            second.value: page.u.bounds[1]
                            first.onMoved: boundsTimer.restart()
                            second.onMoved: boundsTimer.restart()
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Select {
                                objectName: "radialRange"
                                Layout.fillWidth: true; Layout.minimumWidth: 0
                                uiScale: page.s
                                model: ["1000", "5000", "10000", "25000", "50000", page.t("Вся галактика", "Whole galaxy")]
                                displayText: page.radialLimit >= page.u.fullRadius ? page.t("Вся галактика", "Whole galaxy") : page.radialLimit.toFixed(0)
                                onActivated: {
                                    page.radialLimit = currentIndex === 5 ? page.u.fullRadius : Number(currentText)
                                    bridge.setBounds(Math.min(page.u.bounds[0], page.radialLimit), Math.min(page.u.bounds[1], page.radialLimit), page.u.bounds[2], page.u.bounds[3])
                                }
                            }
                            DarkButton {
                                objectName: "wholeGalaxy"
                                text: page.t("Вся галактика", "Whole galaxy")
                                uiScale: page.s
                                onClicked: {
                                    page.radialLimit = page.u.fullRadius
                                    bridge.setBounds(0, page.u.fullRadius, page.u.bounds[2], page.u.bounds[3])
                                }
                            }
                        }
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#34414d"; Layout.topMargin: 3 * page.s }
                        Text {
                            text: page.t("Высота Y", "Height Y")
                            color: "#dce6ec"; font.pixelSize: 12 * page.s
                            font.bold: true; font.letterSpacing: 0.6 * page.s
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8 * page.s
                            Repeater {
                                model: [0,1]
                                TextField {
                                    required property int modelData
                                    Layout.fillWidth: true; Layout.minimumWidth: 0
                                    implicitHeight: 30 * page.s
                                    font.pixelSize: 13 * page.s; color: "#edf2f4"
                                    text: page.u.bounds[modelData + 2].toFixed(0)
                                    selectByMouse: true
                                    validator: DoubleValidator { bottom: -6000; top: 6000; decimals: 0 }
                                    background: Rectangle { color: "#101820"; border.color: parent.activeFocus ? "#f5ba63" : "#394650" }
                                    onEditingFinished: page.setHeightBound(modelData, text)
                                }
                            }
                        }
                        DualRange {
                            id: vertical
                            Layout.fillWidth: true
                            from: -6000; to: 6000; stepSize: 100
                            first.value: page.u.bounds[2]
                            second.value: page.u.bounds[3]
                            first.onMoved: boundsTimer.restart()
                            second.onMoved: boundsTimer.restart()
                        }
                        Timer {
                            id: boundsTimer
                            interval: 200
                            onTriggered: bridge.setBounds(radial.first.value, radial.second.value, vertical.first.value, vertical.second.value)
                        }
                        Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#34414d"; Layout.topMargin: 2 * page.s }
                        Text {
                            text: page.t("На всей карте", "Across the map")
                            color: "#a9bac5"; font.pixelSize: 10 * page.s; font.bold: true
                        }
                        Text {
                            text: page.num(page.u.candidateCount)
                            color: "#edf2f4"; font.pixelSize: 24 * page.s
                            font.weight: Font.DemiBold
                        }
                        Caption { text: page.t("планет-кандидатов", "candidate planets"); uiScale: page.s }
                        Item { Layout.preferredHeight: 16 * page.s }
                    }
                }
            }

            Rectangle {
                Layout.fillHeight: true; Layout.fillWidth: true
                Layout.minimumWidth: 0
                color: "#151c24"; border.color: "#303a44"
                radius: 4 * page.s; clip: true
                ColumnLayout {
                    anchors.fill: parent; spacing: 0
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 48 * page.s
                        Layout.leftMargin: 12 * page.s; Layout.rightMargin: 12 * page.s
                        spacing: 8 * page.s
                        Text {
                            text: page.t("Плотность подходящих планет", "Density of matching planets")
                            color: "#edf2f4"; font.pixelSize: 16 * page.s
                            font.weight: Font.DemiBold; Layout.fillWidth: true; elide: Text.ElideRight
                        }
                        Text {
                            text: page.hoverName || page.mapReadout
                            color: "#9caebb"; font.pixelSize: 12 * page.s
                            visible: !page.veryNarrow
                        }
                        Caption { text: page.t("Палитра", "Palette"); uiScale: page.s }
                        Select {
                            uiScale: page.s
                            model: page.ru ? ["Янтарная", "Классическая"] : ["Amber", "Classic"]
                            currentIndex: page.u.palette === "classic" ? 1 : 0
                            Layout.preferredWidth: 133 * page.s
                            onActivated: bridge.option("palette", currentIndex === 1 ? "classic" : "sight")
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#303a44" }
                    Item {
                        id: mapArea
                        Layout.fillWidth: true; Layout.fillHeight: true
                        Chart {
                            id: chart
                            objectName: "chart"
                            anchors.fill: parent
                            clip: true
                            Component.onCompleted: bridge.attachChart(chart)
                            onPicked: (x,z,name) => bridge.pick(x,z,name)
                            onHovered: name => page.hoverName = name
                            onReadout: text => page.mapReadout = text
                        }
                        Row {
                            anchors.right: parent.right; anchors.top: parent.top
                            anchors.margins: 10 * page.s
                            spacing: 5 * page.s
                            DarkButton { text: "+"; uiScale: page.s; onClicked: chart.zoom(.8) }
                            DarkButton { text: "−"; uiScale: page.s; onClicked: chart.zoom(1.25) }
                            DarkButton { text: page.t("Обзор карты", "Map overview"); uiScale: page.s; onClicked: bridge.focus_map() }
                            DarkButton { text: page.t("К кораблю", "Find ship"); uiScale: page.s; onClicked: bridge.centerShip() }
                        }
                    }
                    Rectangle { Layout.fillWidth: true; Layout.preferredHeight: 1; color: "#334049" }
                    RowLayout {
                        Layout.fillWidth: true; Layout.preferredHeight: 72 * page.s
                        Layout.leftMargin: 12 * page.s; Layout.rightMargin: 12 * page.s; spacing: 12 * page.s
                        Rectangle { Layout.preferredWidth: 2 * page.s; Layout.preferredHeight: 32 * page.s; color: "#e8b878" }
                        ColumnLayout {
                            Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 4 * page.s
                            Text {
                                text: page.t("Планеты в ячейке: ", "Planets in cell: ") + page.num(page.u.cellCandidates)
                                color: "#edf2f4"; font.pixelSize: 14 * page.s; font.weight: Font.DemiBold
                                Layout.fillWidth: true; elide: Text.ElideRight
                            }
                            Caption {
                                text: page.t("Радиус поиска ", "Search radius ") + page.num(page.u.expRadius) + page.t(" св. лет от центра", " ly from center")
                                uiScale: page.s; Layout.fillWidth: true; elide: Text.ElideRight
                            }
                            Caption {
                                objectName: "areaDistanceLabel"
                                text: page.u.areaDistance >= 0
                                    ? page.t("От корабля до центра: ", "Ship to center: ") + page.num(page.u.areaDistance) + page.t(" св. лет", " ly")
                                    : page.t("Положение корабля неизвестно", "Ship position unknown")
                                uiScale: page.s; Layout.fillWidth: true; elide: Text.ElideRight
                            }
                        }
                        DarkButton {
                            objectName: "openSurveyArea"
                            text: page.t("Найти системы", "Find systems"); uiScale: page.s
                            selected: page.u.atlasDataReady
                            enabled: !page.u.progress.busy
                            onClicked: bridge.openRegion(false)
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: page.u.progress.busy ? 44 * page.s : 32 * page.s
                        color: "#141b21"
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12 * page.s; anchors.rightMargin: 12 * page.s
                            anchors.topMargin: 4 * page.s; anchors.bottomMargin: 4 * page.s
                            spacing: 4 * page.s
                            RowLayout {
                                Layout.fillWidth: true
                                Caption {
                                    text: page.u.progress.busy ? page.u.progress.text : (page.u.atlasDataReady ? (page.u.progress.text || page.u.cacheStatus) : page.t("Загрузите данные, чтобы увидеть планеты на карте", "Download data to see candidate planets on the map"))
                                    uiScale: page.s; Layout.fillWidth: true; Layout.minimumWidth: 0
                                    elide: Text.ElideRight
                                }
                                Caption { visible: page.u.progress.busy; text: page.u.progress.elapsed || ""; uiScale: page.s }
                                Caption {
                                    visible: page.u.progress.busy
                                    text: page.u.progress.percent < 0 ? "…" : page.u.progress.percent + "%"
                                    uiScale: page.s
                                    color: "#f5ba63"
                                }
                            }
                            ProgressBar {
                                id: progressBar
                                visible: page.u.progress.busy
                                Layout.fillWidth: true
                                implicitHeight: 4 * page.s
                                from: 0; to: 100
                                value: Math.max(0, page.u.progress.percent)
                                background: Rectangle { color: "#2d3a44" }
                                contentItem: Item {
                                    Rectangle {
                                        width: parent.width * progressBar.visualPosition
                                        height: parent.height; color: "#f5ba63"
                                    }
                                }
                            }
                        }
                    }
                }
            }

        }
    }
    Connections {
        target: bridge
        function onFocusChart(x,z,span) { chart.center(x,z,span) }
    }
}
