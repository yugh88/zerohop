# Step 1 · label mapping between Kaggle and Zenodo

## Mapping (only pairs that mean the same thing; set in v1.3 by reading samples)

| Kaggle | Zenodo | why |
|---|---|---|
| Storage | Fileservice | both hold requests for access to shared folders / file shares |
| Hardware | Computer-Services | devices: computers, printers, peripherals |
| Access | Active Directory | accounts and access rights |

Left out:

- zenodo: O365 (mail and Office: split across Kaggle's Administrative rights and Storage), Software (no Kaggle equivalent), EOL (automated end-of-life notices), Support general (catch-all)
- kaggle: HR Support, Purchase, Internal Project, Miscellaneous, Administrative rights

## Kaggle → Zenodo (model trained on Kaggle's 8 topics)

**current** (923 tickets): accuracy over all labels 75.5%; argmax over the shared labels only 83.6%; predicted a label the test company cannot have 18.4%; chance 33.3% uniform / 74.1% majority.

| true label | predicted (counts, seeds averaged) |
|---|---|
| Access | Access 64, Miscellaneous 42, Hardware 16, HR Support 6, Storage 3, Administrative rights 1, Purchase 1 |
| Hardware | Miscellaneous 63, Hardware 33, HR Support 5, Access 2, Administrative rights 1, Purchase 1, Storage 1 |
| Storage | Storage 600, Miscellaneous 33, Hardware 31, HR Support 15, Access 3, Administrative rights 2 |

**deberta** (923 tickets): accuracy over all labels 70.1%; argmax over the shared labels only 83.2%; predicted a label the test company cannot have 22.8%; chance 33.3% uniform / 74.1% majority.

| true label | predicted (counts, seeds averaged) |
|---|---|
| Access | Access 52, Miscellaneous 46.3, Hardware 17, HR Support 14, Purchase 1.3, Storage 1.3, Administrative rights 1 |
| Hardware | Miscellaneous 57.7, Hardware 31.3, HR Support 8.7, Access 3.7, Purchase 2.7, Administrative rights 2 |
| Storage | Storage 563.7, Miscellaneous 53.7, Hardware 38, HR Support 16.7, Access 5.7, Purchase 4.7, Administrative rights 1.7 |


## Zenodo → Kaggle (model trained on Zenodo's 7 labels)

**current** (23519 tickets): accuracy over all labels 21.2%; argmax over the shared labels only 43.3%; predicted a label the test company cannot have 66.8%; chance 33.3% uniform / 57.9% majority.

| true label | predicted (counts, seeds averaged) |
|---|---|
| Active Directory | Active Directory 3418, Support general 1544, O365 1267, Software 799, Fileservice 67, Computer-Services 30 |
| Computer-Services | Support general 5337, O365 2978, Active Directory 2177, Software 2073, Computer-Services 837, Fileservice 215 |
| Fileservice | Support general 1173, Fileservice 743, O365 400, Active Directory 303, Software 141, Computer-Services 17 |

**deberta** (23519 tickets): accuracy over all labels 3.7%; argmax over the shared labels only 35.3%; predicted a label the test company cannot have 93.7%; chance 33.3% uniform / 57.9% majority.

| true label | predicted (counts, seeds averaged) |
|---|---|
| Active Directory | O365 3797.3, Support general 2106, Software 844.3, Active Directory 196.7, Fileservice 153.3, EOL 26.7, Computer-Services 0.7 |
| Computer-Services | O365 7229.7, Support general 4265.3, Software 1581, Fileservice 339.7, EOL 111.3, Active Directory 82.3, Computer-Services 7.7 |
| Fileservice | Support general 1121.7, O365 840.3, Fileservice 664, Software 105.7, Active Directory 36.3, EOL 9 |

## 20 examples per mapped label

### Storage (Kaggle) = Fileservice (Zenodo)

Kaggle:

- debtors access on july pm debtors hello please replicate debtors folder she going replace starting st thanks accounts receivable accountant 
- remove the fusion control mailbox from outlook profile sent friday mailbox removal hi can you please remove fusion control mailbox profile t
- wants to access account documentation pm wants documentation job listings ecosystems accept decline
- on the new called user explained how manage permissions folders hello attached guideline managing permissions kind regards engineer thursday
- wants to access a tuesday march wants allocated accept decline
- folder for project on storage folder storage dear please create folder storage members persons work thanks best regards senior tester
- network access friday pm importance high hi guys give storage kickoff urgently thanks client director registered under number whose register
- wants to access account documentation wants documentation kindly ask folder thank accept decline requests
- reduce quota friday march pm reduce quota hello please reduce quota currently around thanks
- access to to data pm re high priority importance high hello please also provide copied file questions please let thanks high priority hello 
- access to storage social pictures hello please provide file storage kickoff sub folders thank wednesday re social pictures hi unfortunately 
- full mailbox sent wednesday undeliverable your password expire days failed these or groups recipient mailbox full can accept please try mess
- wants to access start up wants mandatory trainings accept decline requests
- access to virtual cards mailbox virtual cards mailbox hi please give mailbox thank
- mailbox capacity increase mailbox increase hi guys can you please increase have more left can delete running out space thank you best regard
- no access to storage access dear please help with issue need access but can thank you manager en
- mailbox quota increase tuesday mailbox size almost dear received which saying mailbox almost please possible increase mailbox size till ment
- delete folder thursday july pm delete folder hi please assist deleting folder cannot must document checked out invisible thank leader
- access to pm re migration hi thank unfortunately cannot site refer please site owner anyone informed about transfer migration hello move bey
- canada protected backup on canada protected backup hello please assign provide information please provide protected backup information envir

Zenodo (raw text, PII tags from the publisher):

- File Share Access - [TICKET ID] - [USERNAME]. Alissa ([COMPANY]. [LOCATION])Service Request: File Share Access Grant access to file share fo
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]-[PASSWORD]. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]. [LOCATION])Service Request: File Share Access Grant access to file share for the follow
- Liberação de acesso pasta J: Marketing.Bom dia! Preciso que me liberem o acesso a pasta J: Marketing.
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]A. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]. ESBA)Service Request: File Share Access Grant access to file share for the following us
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]A. [LOCATION])
- File Share Access - [TICKET ID] - [NAME]. [NAME] ([COMPANY]. [LOCATION])
- Remove File Share Access - [TICKET ID] - [NAME] ([COMPANY]A. [LOCATION])
- [TICKET ID] - New Support Ticket received - File Share Access - [TICKET ID] - [NAME]. ([COMPANY]. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]A. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]A. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]. [LOCATION])Service Request: File Share Access Grant access to file share for the follow
- File Share Access - [TICKET ID] - [ADDRESS] ([COMPANY]A. [LOCATION])
- [TICKET ID] - A Support Ticket was forwarded to you - Ingreso a J desde notebook
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]A. [LOCATION])
- File Share Access - [TICKET ID] - [NAME] ([COMPANY]. [LOCATION])Service Request: File Share Access Grant access to file share for the follow
- Preciso que libere acesso à pasta J/RH

### Hardware (Kaggle) = Computer-Services (Zenodo)

Kaggle:

- oracle fusion application wrong tasks for july pm application wrong tasks hi guess right question forward right application available tasks 
- alert flood open alarm end original message sent tuesday march alert flood open alarm end date device name device flood open alarm end nothi
- backpack for laptop tuesday purchase backpack hello backpack thanks developer
- no access to from sent friday july access hello problem solved was because docker created bridge conflicted with current disabled bridge was
- trial balance trial balance hi please thank kind regards tuesday october pm trial balance hi please assist thank best regards application en
- new access pm re migration how information hi thread she helping please her migrating thank thursday pm migration how information hello move
- fan on laptop very audible fan laptop very audible hi fan laptop very loud like yesterday today taken repair kind regards administrator
- security certificate prompt sent thursday re issue hi update here still get prompt for certificates if helps sent tuesday issue hi we kindly
- new sites on tuesday july pm sites hi guys want ask additional sites added how please regards director
- cannot open self service portal sent tuesday february cannot open self portal hello ticket logged for connected again still able access port
- adapter issues sent monday october adapter issues hi could you please investigate every have lot issues with laptop adapter unstable connect
- ticket for notebook repair friday pm notebook repair va
- cannot access re hello could you please share some more information about error you getting or exact step you getting stuck requirements for
- setting up a phone for managers setting phone hello solution two phone besides personal extensions phone bind publicly available phone numbe
- new pas florin wrong sent wednesday november wrong hi if relates but we have following issue we presented month end forecasts results was al
- en pro failure sent wednesday re en pro failure ca unlock la si reset password la sa inca si ne best regards senior engineer en sent wednesd
- devices rack july pm devices rack hello please then probably reach assist finding out devices marked belong unable discover information obta
- projects should be going to and pm issues good morning unfortunately cannot log credentials working seeing approvals report listed issue log
- mobile phone request wednesday pm mobile phone hi please kind bellow mobile phone assign guys kind regards senior engineer wednesday pm re m
- public static urgent public static urgent hello offering client client has defined which allowed application because offering usually workin

Zenodo (raw text, PII tags from the publisher):

- Scannen mit [SERVER] nicht möglich für meinen Account
- Instalacao Impressora Na Rede
- CONFIGURAÇÃO DA IMPRESSORA - DIGITALIZAR[LOCATION]E-MAIL
- [TICKET ID] - New Support Ticket received - actualizar controlador de impresora
- [TICKET ID] - New Support Ticket received - connect to printers - not urgent at all
- [TICKET ID] - New Support Ticket received - instalacion de impresoras [SERVER] y 03
- Suporte com impressora
- [TICKET ID] - New Support Ticket received - instalacion de impresora parral
- Impressora do[LOCATION]II falhando/borrando a impressão.
- Wireless driver for [NAME]When he unplugs and reconnects her laptop. it doesnt connect - I suspect its a driver issue. Can anyone help pleas
- [TICKET ID] - New Support Ticket received - Scanner will not work
- Printer Access
- [TICKET ID] - New Support Ticket received - Britos LapTop
- [TICKET ID] - New Support Ticket received - Growout Room spooling printer issue
- [TICKET ID] - New Support Ticket received - Computer [NAME]
- [TICKET ID] - New Support Ticket received - Configuração de Impressora
- [TICKET ID] - New Support Ticket received - Fuser error on [SERVER]
- [TICKET ID] - New Support Ticket received - Printer doesnt work
- Computador travando. muito lento
- [TICKET ID] - New Support Ticket received - problema com a impressora zebra na semente básica

### Access (Kaggle) = Active Directory (Zenodo)

Kaggle:

- account hi please credentials
- visual studio subscription expired tuesday pm visual studio subscription expired hello today visual studio license expired error after licen
- password reset re expire days hi unfortunately allow change passwords without assistance way around restriction regards pm expire days impor
- on client site cannot change domain password sent thursday december client site cannot change domain password hello was informed domain pass
- confluence account confluence hi want confluence conf help thank
- domain password reset thursday hello please regards tester
- password july pm hello client has received please review let related client unsure applies forward hearing back please let questions date fr
- account pm hi regular make regular tasks please asap because discovered issue tried make changes within where moment stuck moment best regar
- for users tuesday pm users hello colleagues provided order view function properly opening tend slow suggested installed which public users w
- employee current expense account details re expense details hello enable report reasons seems cannot run properly extracts columns kind rega
- rights on for new colleague rights colleague hi colleague clients collector his user same rights example thank developer
- confluence request confluence hello confluence attached confluence form more information please thanks developer
- git account november pm git hi please create named git ad him migration git out code orchestration let credentials kind regards technical co
- confluence and are not working the and belgrade offices sent tuesday confluence issue dear please be informed confluence app running could y
- lost security badge sent monday lost badge hi could you please block old badge have lost also could you please initiate procedure obtain one
- subscription id for re subscription id hi provide subscription id part lead android developer added later than rest beneficial he subscripti
- as available friday pm ref card si se la
- account for search search dear never expire search users ad regards engineer
- unblock user on net sent tuesday re unblock hello please raise ticket assign thanks engineer sent monday unblock hi working involve connecti
- removing restriction of not having administrator rights wednesday pm removing restriction having administrator rights again administrator ri

Zenodo (raw text, PII tags from the publisher):

- Restrição de acessoBom dia! Por gentileza. no grupo J a pasta Relatório - estoque fazer uma restrição de acesso. sendo disponivel apenas par
- Acessos[LOCATION]para time TI [ADDRESS] America
- SR290606 Leaving employee: The user [NAME] ([COMPANY]; [LOCATION]) is going to leave [COMPANY] on 02;01;2018
- urgent: create AD-account for [NAME]
- [TICKET ID] - New Support Ticket received - Cadastrar usuário + compra de equipamento -[LOCATION]13362
- Add User to AD-Group
- Problem with my user
- [TICKET ID] - New Support Ticket received - espelhamento de usuario
- SR290626 Leaving employee: The user [NAME] ([COMPANY]; [LOCATION]) is going to leave [COMPANY] on 02;01;2018
- Basis User - [TICKET ID] -Service Request: Basis User Create Windows account for internal user Firstname: [NAME] Lastname: [NAME] Cost Cente
- Acces au [COMPANY] Interne
- Basis User - [TICKET ID] - [NAME]. [NAME] ([COMPANY]. [LOCATION])Service Request: Basis User Create Windows account for internal user [USERN
- Entfernen von F1-Duplikaten im Active Directory
- Excluir Laptop AD
- Edit Rechte auf AD Gruppe: [SERVER]_Publishing Bitte[LOCATION]Rechte für die User-Pflege auf die folgende AD-Gruppe erteilen: [SERVER]_Publi
- Light User - [USERNAME] -Service Request: Light User Create Light user for Firstname: [NAME] Lastname: [NAME] Cost Center: 47046 Company: [C
- [TICKET ID] - New Support Ticket received - [NAME] não consegue acessar seu computador
- new computer
- Reset the password asap
- user setup
