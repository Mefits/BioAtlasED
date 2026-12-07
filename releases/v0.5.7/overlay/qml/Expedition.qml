import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import BioAtlas 1.0

Item {
    id: page
    property real s: bridge.scale / 100
    property bool ru: bridge.locale === "ru"
    property var u: bridge.ui
    property bool narrow: width / s < 1220
    property bool hasTarget: !!u.summary.target
    property bool canPlan: !u.progress.busy && u.summary.systems > 0
    property bool inspectingTarget: hasTarget && u.summary.target === u.summary.name
    property string hoverName: ""
    property string mapReadout: "X / Z"
    property bool detailsOpen: false
    property int planetIndex: 0
    property var planet: { var n = u.summary.planetCount; return bridge.planetInfo(planetIndex) }
    function t(a, b) { return ru ? a : b }
    function coord(n) { return Number(n || 0).toFixed(1).replace(".", ru ? "," : ".") }
    function money(n) { return (Number(n || 0) / 1e6).toFixed(2).replace(".", ru ? "," : ".") }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16 * page.s
        spacing: 8 * page.s

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 48 * page.s
            spacing: 12 * page.s
            ColumnLayout {
                Layout.fillWidth: true; spacing: 2 * page.s
                Text { text: page.t("Экспедиция", "Expedition"); color: "#eff4f6"; font.pixelSize: 24 * page.s; font.weight: Font.DemiBold }
            }
            Caption { visible: !page.narrow; text: page.t("Систем под фильтрами: ", "Systems matching filters: ") + (page.u.summary.systems || 0); uiScale: page.s }
            Caption { visible: page.u.progress.busy; text: page.u.progress.text || ""; color: "#e8c17f"; uiScale: page.s; Layout.maximumWidth: 300 * page.s; elide: Text.ElideRight }
        }

        Rectangle {
            Layout.fillWidth: true; Layout.preferredHeight: 52 * page.s
            radius: 4 * page.s; color: "#181f27"; border.color: "#35424e"
            Flickable {
                id: toolView
                anchors.fill: parent; anchors.leftMargin: 12 * page.s; anchors.rightMargin: 12 * page.s
                contentWidth: Math.max(width, tools.implicitWidth); contentHeight: height
                clip: true; boundsBehavior: Flickable.StopAtBounds
                RowLayout {
                    id: tools; height: toolView.height; spacing: 8 * page.s
                    Caption { text: page.t("Радиус района", "Area radius"); uiScale: page.s }
                    Select {
                        id: expRadius
                        model: ["100","250","500","750","1000"]
                        currentIndex: Math.max(0, model.indexOf(String(page.u.expRadius)))
                        implicitWidth: 95 * page.s; uiScale: page.s
                        onActivated: bridge.option("expRadius", currentText)
                    }
                    Rectangle { width: 1; Layout.preferredHeight: 24 * page.s; color: "#394652" }
                    Caption { text: page.t("Лимит остановок", "Stop limit"); uiScale: page.s }
                    SpinBox { id: limit; from: 1; to: 200; value: page.u.limit; editable: true; implicitWidth: 104 * page.s; onValueModified: bridge.option("limit", value) }
                    Caption { text: page.t("Дальность прыжка, св. лет", "Jump range, ly"); uiScale: page.s }
                    Select {
                        id: jumpInput; model: ["50","60","70","80","90","100"]
                        editable: true; implicitWidth: 104 * page.s; uiScale: page.s
                        property bool editing: false; property string draft: ""
                        Binding on editText { when: !jumpInput.editing; value: page.u.jump; restoreMode: Binding.RestoreNone }
                        onActiveFocusChanged: { if (activeFocus) { editing=true; draft=editText } else if (editing) { bridge.option("jump", draft); editing=false } }
                        onEditTextChanged: if (editing) draft = editText
                        onActivated: bridge.option("jump", currentText)
                        onAccepted: bridge.option("jump", editText)
                    }
                    Caption { text: page.t("Доп. виды", "Extra species"); uiScale: page.s }
                    Select {
                        model: page.ru ? ["Только цели", "От 19 млн", "От 16 млн", "От 12 млн", "Все дополнительные"] : ["Targets only", "From 19 M", "From 16 M", "From 12 M", "All extras"]
                        currentIndex: Math.max(0, ["Только цели", "От 19 млн", "От 16 млн", "От 12 млн", "Все дополнительные"].indexOf(page.u.extra))
                        implicitWidth: 172 * page.s; uiScale: page.s
                        onActivated: bridge.option("extra", ["Только цели", "От 19 млн", "От 16 млн", "От 12 млн", "Все дополнительные"][currentIndex])
                    }
                    Item { Layout.fillWidth: true; Layout.minimumWidth: 4 * page.s }
                    DarkButton { text: page.t("Обновить район", "Refresh area"); uiScale: page.s; enabled: !page.u.progress.busy; onClicked: bridge.openRegion(true) }
                    DarkButton { visible: page.u.progress.busy; text: page.t("Стоп", "Stop"); uiScale: page.s; onClicked: bridge.cancel() }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true; Layout.fillHeight: true
            spacing: 12 * page.s
            Rectangle {
                Layout.fillHeight: true; Layout.fillWidth: true
                Layout.minimumWidth: 320 * page.s
                Layout.preferredWidth: Math.max(400 * page.s, page.width * 0.56)
                color: "#151c23"; border.color: "#34414d"; radius: 4 * page.s; clip: true
                ColumnLayout {
                    anchors.fill: parent; anchors.margins: 1; spacing: 0
                    Chart {
                        id: chart; objectName: "chart"
                        Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                        Component.onCompleted: bridge.attachChart(chart)
                        onPicked: (x,z,name) => bridge.pick(x,z,name)
                        onHovered: name => page.hoverName=name
                        onReadout: text => page.mapReadout=text
                    }
                    Rectangle {
                        Layout.fillWidth: true; Layout.preferredHeight: 42 * page.s
                        color: "#1a222a"; border.color: "#35424e"
                        RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 9 * page.s; anchors.rightMargin: 8 * page.s
                            spacing: 8 * page.s
                            Caption { text: page.hoverName || page.mapReadout; uiScale: page.s; color: "#b8c5ce"; Layout.fillWidth: true; Layout.minimumWidth: 0; elide: Text.ElideRight }
                            Select {
                                model: page.ru ? ["Янтарная", "Классическая"] : ["Amber", "Classic"]
                                currentIndex: page.u.palette === "classic" ? 1 : 0
                                uiScale: page.s; implicitWidth: 124 * page.s
                                onActivated: bridge.option("palette", currentIndex === 1 ? "classic" : "sight")
                            }
                            DarkButton { text: "+"; uiScale: page.s; onClicked: chart.zoom(0.8) }
                            DarkButton { text: "−"; uiScale: page.s; onClicked: chart.zoom(1.25) }
                            DarkButton { text: page.t("Весь район", "Full area"); uiScale: page.s; onClicked: bridge.focus_map() }
                            DarkButton { text: page.t("К кораблю", "Find ship"); uiScale: page.s; onClicked: bridge.centerShip() }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillHeight: true; Layout.fillWidth: true
                Layout.minimumWidth: 332 * page.s
                Layout.preferredWidth: Math.max(365 * page.s, page.width * 0.44)
                spacing: 8 * page.s

                RowLayout {
                    Layout.fillWidth: true; Layout.preferredHeight: 44 * page.s
                    spacing: 8 * page.s
                    DarkButton {
                        id: routeButton; objectName: "planRouteButton"
                        text: page.u.hasRoute ? page.t("Перестроить маршрут", "Rebuild route") : page.t("Построить маршрут", "Build route")
                        selected: !page.u.hasRoute
                        uiScale: page.s; font.pixelSize: 15 * page.s; font.bold: true
                        leftPadding: 16 * page.s; rightPadding: 16 * page.s
                        topPadding: 8 * page.s; bottomPadding: 8 * page.s
                        enabled: page.canPlan
                        onClicked: bridge.planRoute()
                    }
                    Item { Layout.fillWidth: true }
                    DarkButton { visible: page.u.hasRoute; text: page.t("Все остановки", "All stops"); uiScale: page.s; onClicked: routePopup.open() }
                }

                Caption {
                    objectName: "routeEmptyHint"
                    visible: !page.u.hasRoute
                    text: page.u.progress.busy
                        ? page.t("Дождитесь завершения операции", "Wait for the current operation")
                        : page.u.summary.systems > 0
                            ? page.t("Проверьте дальность прыжка и постройте маршрут", "Check your jump range, then build a route")
                            : page.t("Нет подходящих систем. Проверьте фильтры или обновите район", "No matching systems. Check your filters or refresh the area")
                    uiScale: page.s; Layout.fillWidth: true; wrapMode: Text.WordWrap
                }
                Rectangle {
                    objectName: "routeTargetPanel"
                    visible: page.u.hasRoute
                    Layout.fillWidth: true; Layout.preferredHeight: targetColumn.implicitHeight + 24 * page.s
                    color: "#202a2f"; border.color: "#3a464d"; radius: 4 * page.s
                    Rectangle {
                        anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
                        anchors.margins: 1; width: 2 * page.s; color: page.hasTarget ? "#e8b878" : "#596872"
                    }
                    ColumnLayout {
                        id: targetColumn
                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                        anchors.margins: 12 * page.s; spacing: 4 * page.s
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8 * page.s
                            Caption {
                                text: page.hasTarget ? page.t("Остановка ", "Stop ") + page.u.summary.routeGoal + page.t(" из ", " of ") + page.u.summary.routeTotal : page.t("Остановок: ", "Stops: ") + page.u.summary.routeTotal
                                color: "#e8b878"; uiScale: page.s; Layout.fillWidth: true
                            }
                            Caption {
                                text: page.t("Посещено: ", "Visited: ") + page.u.summary.routeVisited
                                      + (page.u.summary.routeSkipped ? page.t(" · Пропущено: ", " · Skipped: ") + page.u.summary.routeSkipped : "")
                                uiScale: page.s
                            }
                        }
                        Text {
                            objectName: "routeTargetName"
                            text: page.u.summary.target || page.t("Нет активной остановки", "No active stop")
                            font.family: "Segoe UI"; font.pixelSize: 20 * page.s; font.weight: Font.DemiBold
                            color: "#edf2f4"; Layout.fillWidth: true; elide: Text.ElideMiddle
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 8 * page.s
                            Caption {
                                text: !page.hasTarget ? "" : page.u.summary.targetHere
                                    ? page.t("Корабль уже в этой системе", "Your ship is in this system")
                                    : page.t("Вставьте название в поиск на карте галактики Elite", "Paste the name into the Elite galaxy map search")
                                uiScale: page.s; Layout.fillWidth: true; Layout.minimumWidth: 0; wrapMode: Text.WordWrap
                            }
                            DarkButton {
                                objectName: "copyRouteTarget"
                                visible: page.hasTarget; enabled: page.hasTarget
                                text: page.t("Копировать название", "Copy name")
                                selected: true; uiScale: page.s; onClicked: bridge.copyRouteTarget()
                            }
                        }
                        Caption {
                            visible: page.u.routeDistance !== null && page.u.routeDistance !== undefined
                            text: page.t("Между остановками: ", "Between stops: ")
                                  + page.coord(page.u.routeDistance) + page.t(" св. лет", " ly")
                            uiScale: page.s; Layout.fillWidth: true; wrapMode: Text.WordWrap
                        }
                        Caption {
                            objectName: "copyReceipt"
                            visible: !!page.u.copyNotice; text: page.u.copyNotice || ""
                            color: "#b8c5ce"; uiScale: page.s; Layout.fillWidth: true; elide: Text.ElideMiddle
                        }
                        Flow {
                            visible: page.hasTarget
                            Layout.fillWidth: true; spacing: 4 * page.s
                            DarkButton { objectName: "showActiveStop"; visible: !page.inspectingTarget; text: page.t("Показать активную остановку", "Show active stop"); uiScale: page.s; onClicked: bridge.selectStop(page.u.summary.target) }
                            DarkButton { visible: page.inspectingTarget && page.u.summary.routeGoal > 1; text: page.t("Назад", "Previous"); Accessible.name: page.t("Предыдущая остановка маршрута", "Previous route stop"); uiScale: page.s; onClicked: bridge.previousTarget() }
                            DarkButton { objectName: "nextSystem"; visible: page.inspectingTarget; enabled: page.u.summary.targetHere; text: page.t("Следующая остановка", "Next stop"); uiScale: page.s; onClicked: bridge.nextTarget() }
                            DarkButton { objectName: "skipActiveStop"; visible: page.inspectingTarget && !page.u.summary.targetHere; text: page.t("Пропустить остановку", "Skip stop"); uiScale: page.s; onClicked: bridge.skip() }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true; Layout.preferredHeight: systemColumn.implicitHeight + 24 * page.s
                    color: "#192128"; border.color: "#334049"; radius: 4 * page.s
                    ColumnLayout {
                        id: systemColumn
                        anchors.left: parent.left; anchors.right: parent.right
                        anchors.top: parent.top; anchors.margins: 12 * page.s
                        spacing: 8 * page.s
                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: page.inspectingTarget ? page.t("Система на маршруте", "Route system") : page.t("Выбранная система", "Selected system"); font.pixelSize: 12 * page.s; font.weight: Font.DemiBold; color: "#98b0bb" }
                            Item { Layout.fillWidth: true }
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 12 * page.s
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.minimumWidth: 0; spacing: 4 * page.s
                                Text {
                                    visible: !page.inspectingTarget
                                    text: page.u.summary.name || page.t("Выберите систему на карте", "Select a system on the map")
                                    color: "#f1f5f7"; font.pixelSize: 20 * page.s; font.weight: Font.DemiBold
                                    Layout.fillWidth: true; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.Wrap
                                }
                                Caption {
                                    text: page.t("Планеты под фильтрами: ", "Planets matching filters: ") + (page.u.summary.planetCount || 0)
                                    visible: !!page.u.summary.name
                                    uiScale: page.s; Layout.fillWidth: true
                                }
                            }
                            ColumnLayout {
                                spacing: 0
                                Text { text: page.money(page.u.summary.potential); color: "#edf2f4"; font.pixelSize: 20 * page.s; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignRight; Layout.alignment: Qt.AlignRight }
                                Caption { text: page.t("млн CR · оценка", "M CR · estimate"); uiScale: page.s; Layout.alignment: Qt.AlignRight }
                            }
                        }
                        Flow {
                            Layout.fillWidth: true; spacing: 8 * page.s
                            DarkButton { objectName: "copySystem"; visible: !page.inspectingTarget; enabled: !!page.u.summary.name; text: page.t("Копировать систему", "Copy system"); uiScale: page.s; onClicked: bridge.copyCurrent() }
                        }
                        Caption { visible: !page.u.hasRoute && !!page.u.copyNotice; text: page.u.copyNotice || ""; color: "#b8c5ce"; uiScale: page.s; Layout.fillWidth: true; elide: Text.ElideRight }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true; Layout.preferredHeight: 25 * page.s
                    Text { text: page.t("Планеты системы", "System planets"); color: "#dce7eb"; font.pixelSize: 11.5 * page.s; font.bold: true; font.letterSpacing: 0 }
                    Caption { text: String(page.u.summary.planetCount || 0); uiScale: page.s; color: "#a6b5bf" }
                    Item { Layout.fillWidth: true }
                    DarkButton { text: page.t("Подробности ", "Details ") + (page.detailsOpen ? "▴" : "▾"); uiScale: page.s; onClicked: page.detailsOpen = !page.detailsOpen }
                }
                ListView {
                    id: planets; objectName: "expeditionPlanets"
                    Layout.fillWidth: true; Layout.fillHeight: true
                    Layout.minimumHeight: 90 * page.s
                    model: bridge.planetModel; reuseItems: true; clip: true
                    spacing: 8 * page.s; boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { }
                    onCountChanged: if (page.planetIndex >= count) page.planetIndex = 0
                    delegate: PlanetCard {
                        required property var payload
                        required property int index
                        info: payload; selected: page.planetIndex === index
                        onChosen: function(info) { page.planetIndex = index }
                        width: planets.width - 12 * page.s; uiScale: page.s; russian: page.ru
                    }
                    Caption {
                        anchors.centerIn: parent; visible: planets.count === 0
                        text: page.t("В этой системе нет планет под фильтрами", "No planets match the filters in this system"); uiScale: page.s
                    }
                }
                Rectangle {
                    visible: page.detailsOpen && page.u.summary.planetCount > 0
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(146 * page.s, Math.max(80 * page.s, detail.implicitHeight + 16 * page.s))
                    color: "#182329"; border.color: "#36534d"; radius: 4 * page.s; clip: true
                    ScrollView {
                        anchors.fill: parent; anchors.margins: 8 * page.s
                        contentWidth: availableWidth; ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ColumnLayout {
                            id: detail; width: Math.max(0, parent.width - 10 * page.s); spacing: 4 * page.s
                            Text { text: page.planet.fullName || ""; color: "#f0f5f7"; font.pixelSize: 12.5 * page.s; font.bold: true; Layout.fillWidth: true; elide: Text.ElideRight }
                            Caption { text: page.planet.physical || ""; uiScale: page.s; Layout.fillWidth: true }
                            Repeater {
                                model: page.planet.detailsSpecies || []
                                RowLayout {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    Caption { text: modelData.name; uiScale: page.s; Layout.fillWidth: true; elide: Text.ElideRight }
                                    Caption { text: modelData.price ? page.money(modelData.price) : "-"; uiScale: page.s }
                                    Caption { text: modelData.status; uiScale: page.s }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Popup {
        id: routePopup
        anchors.centerIn: parent
        width: Math.min(page.width - 40 * page.s, 620 * page.s)
        height: Math.min(page.height - 40 * page.s, 650 * page.s)
        modal: true; padding: 13 * page.s
        background: Rectangle { color: "#1a232b"; border.color: "#50626a"; radius: 4 * page.s }
        contentItem: ColumnLayout {
            spacing: 8 * page.s
            RowLayout {
                Layout.fillWidth: true
                Text { text: page.t("Остановки маршрута", "Route stops"); color: "#e6edef"; font.pixelSize: 15 * page.s; font.bold: true }
                Item { Layout.fillWidth: true }
                DarkButton { text: "×"; uiScale: page.s; onClicked: routePopup.close() }
            }
            ListView {
                id: routeList; Layout.fillWidth: true; Layout.fillHeight: true
                model: bridge.routeModel; clip: true; spacing: 5 * page.s
                ScrollBar.vertical: ScrollBar { }
                delegate: DarkButton {
                    required property var payload
                    width: routeList.width - 12 * page.s
                    text: payload.index + "  " + payload.name + (payload.visited ? page.t(" · посещена", " · visited") : payload.skipped ? page.t(" · пропущена", " · skipped") : "")
                    uiScale: page.s; navigation: true
                    onClicked: { bridge.selectStop(payload.name); routePopup.close() }
                }
                Caption { anchors.centerIn: parent; visible: routeList.count === 0; text: page.t("Маршрут ещё не составлен", "No route yet"); uiScale: page.s }
            }
        }
    }
    Connections { target: bridge; function onFocusChart(x, z, span) { chart.center(x, z, span) } }
}
