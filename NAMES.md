# Соответствие имён из диаграмм классам кода

В именах в коде нет кириллицы (русскими остались тексты интерфейса, комментарии, сообщения); имена с рисунков 6–9 отображены так:

| Диаграмма | Код |
|---|---|
| АвтоСтавка | `AutoBid` |
| Аукцион | `Auction` |
| ВыборФормата | `FormatChoice` |
| ГлавноеОкно | `MainWindow` |
| ГлавноеОкноСРекомендациями | `MainWindowWithRecommendations` |
| ГолландскийФормат | `DutchFormat` |
| Жалоба | `Complaint` |
| Категория | `Category` |
| КлассическийФормат | `ClassicFormat` |
| КонтроллерАвтоСтавок | `AutoBidController` |
| КонтроллерАвтоСтавокСФорматами | `AutoBidFormatController` |
| КонтроллерЖалоб | `ComplaintController` |
| КонтроллерЛотов | `LotController` |
| КонтроллерЛотовСИсторией | `LotHistoryController` |
| КонтроллерОплаты | `PaymentController` |
| КонтроллерПользователей | `UserController` |
| КонтроллерТоргов | `AuctionController` |
| КонтроллерТорговСФорматами | `FormatAuctionController` |
| Лот | `Lot` |
| ОбработчикТаймера | `TimerHandler` |
| ОкноАвтоСтавки | `AutoBidWindow` |
| ОкноВхода | `LoginWindow` |
| ОкноЖалобы | `ComplaintWindow` |
| ОкноКаталога | `CatalogWindow` |
| ОкноОплаты | `PaymentWindow` |
| ОкноПродавца | `SellerWindow` |
| ОкноПродавцаСФорматом | `SellerFormatWindow` |
| ОкноРекомендаций | `RecommendationsWindow` |
| ОкноТоргов | `AuctionWindow` |
| ОкноУведомлений | `NotificationsWindow` |
| Оплата | `Payment` |
| ОшибкаДоступа | `AccessDenied` |
| ОшибкаПравил | `RuleViolation` |
| ПанельМодератора | `ModeratorPanel` |
| Планировщик | `Scheduler` |
| ПлатёжныйШлюз | `PaymentGateway` |
| Пользователь | `User` |
| Приложение | `Application` |
| ПросмотрЛота | `LotView` |
| Роль | `Role` |
| Сборщик | `Builder` |
| СервисРекомендаций | `RecommendationService` |
| СервисУведомлений | `NotificationService` |
| Сессия | `Session` |
| Система | `System` |
| Ставка | `Bid` |
| СтатусАукциона | `AuctionStatus` |
| СтатусЖалобы | `ComplaintStatus` |
| СтатусЛота | `LotStatus` |
| СтатусОплаты | `PaymentStatus` |
| СтатусУведомления | `NotificationStatus` |
| ТипУведомления | `NotificationType` |
| Уведомление | `Notification` |
| ФорматКупитьСейчас | `BuyNowFormat` |
| ФорматТоргов | `AuctionFormat` |
| ХранилищеАвтоСтавок | `AutoBidStorage` |
| ХранилищеАукционов | `AuctionStorage` |
| ХранилищеЖалоб | `ComplaintStorage` |
| ХранилищеЛотов | `LotStorage` |
| ХранилищеОплат | `PaymentStorage` |
| ХранилищеПользователей | `UserStorage` |
| ХранилищеПросмотров | `ViewStorage` |
| ХранилищеУведомлений | `NotificationStorage` |

Имена методов и атрибутов получены переводом слов (например, `проверитьСтавку` → `check_bid`, `текущаяЦена` → `current_price`, `времяОкончания` → `end_time`, `поТаймеру` → `on_timer`).
