# MHWildsCraftBook

モンスターハンターワイルズの調合レシピ・素材・採取場所を管理できる個人用Webアプリケーションです。

初版では画面にVue 3とTypeScript、REST APIにGoとGin、データベースにMySQLを採用します。AWSのインフラはTerraformで管理します。

- [要件定義書](docs/requirements.md)に、機能、画面構成、完成条件をまとめています。
- [技術スタック定義書](docs/tech-stack.md)に、採用バージョン、選定理由、AWS構成、更新方針をまとめています。
- [アーキテクチャ設計書](docs/architecture.md)では、画面とAPIの役割分担を、登録・検索・作り方の参照・ログインの流れに沿って説明します。
- [データベース設計書](docs/database.md)では、完成品と素材の関係をER図で示し、9テーブルの定義、更新・削除のルール、初期データの投入方法を説明します。
