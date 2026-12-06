-- OnDressMe: esquema completo (PARTE 1 de ondressme-consultas.sql, generado con alembic upgrade head --sql).
-- MySQL lo ejecuta solo la primera vez que arranca el contenedor con el volumen vacío.

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 110df08f71ff

CREATE TABLE account (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    type VARCHAR(10) NOT NULL, 
    email VARCHAR(254) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    email_verified_at DATETIME(6), 
    phone VARCHAR(16), 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    deleted_at DATETIME(6), 
    CONSTRAINT pk_account PRIMARY KEY (id), 
    CONSTRAINT ck_account_type CHECK (type IN ('personal', 'store')), 
    CONSTRAINT uq_account_email UNIQUE (email), 
    CONSTRAINT uq_account_uuid UNIQUE (uuid)
);

INSERT INTO alembic_version (version_num) VALUES ('110df08f71ff');

-- Running upgrade 110df08f71ff -> c49ce004a8d5

CREATE TABLE person (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    account_id BIGINT UNSIGNED NOT NULL, 
    username VARCHAR(30) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    birth_date DATE NOT NULL, 
    height_cm NUMERIC(4, 1) NOT NULL, 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    photo_path VARCHAR(255), 
    banner_path VARCHAR(255), 
    banner_color_hex CHAR(7), 
    CONSTRAINT pk_person PRIMARY KEY (id), 
    CONSTRAINT ck_person_banner_color_hex CHECK (banner_color_hex REGEXP '^#[0-9a-fA-F]{6}$'), 
    CONSTRAINT ck_person_one_banner CHECK (banner_path IS NULL OR banner_color_hex IS NULL), 
    CONSTRAINT ck_person_height_cm CHECK (height_cm BETWEEN 100 AND 250), 
    CONSTRAINT fk_person_account_id_account FOREIGN KEY(account_id) REFERENCES account (id), 
    CONSTRAINT uq_person_account_id UNIQUE (account_id), 
    CONSTRAINT uq_person_username UNIQUE (username), 
    CONSTRAINT uq_person_uuid UNIQUE (uuid)
);

CREATE TABLE store (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    account_id BIGINT UNSIGNED NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    description VARCHAR(500), 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    photo_path VARCHAR(255), 
    banner_path VARCHAR(255), 
    banner_color_hex CHAR(7), 
    CONSTRAINT pk_store PRIMARY KEY (id), 
    CONSTRAINT ck_store_banner_color_hex CHECK (banner_color_hex REGEXP '^#[0-9a-fA-F]{6}$'), 
    CONSTRAINT ck_store_one_banner CHECK (banner_path IS NULL OR banner_color_hex IS NULL), 
    CONSTRAINT fk_store_account_id_account FOREIGN KEY(account_id) REFERENCES account (id), 
    CONSTRAINT uq_store_account_id UNIQUE (account_id), 
    CONSTRAINT uq_store_uuid UNIQUE (uuid)
);

UPDATE alembic_version SET version_num='c49ce004a8d5' WHERE alembic_version.version_num = '110df08f71ff';

-- Running upgrade c49ce004a8d5 -> 5b3daaeeb39b

CREATE TABLE privacy_notice (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    version VARCHAR(20) NOT NULL, 
    document_path VARCHAR(255) NOT NULL, 
    effective_from DATETIME(6) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_privacy_notice PRIMARY KEY (id), 
    CONSTRAINT uq_privacy_notice_version UNIQUE (version)
);

CREATE TABLE account_session (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    account_id BIGINT UNSIGNED NOT NULL, 
    token_hash BINARY(32) NOT NULL, 
    expires_at DATETIME(6) NOT NULL, 
    revoked_at DATETIME(6), 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_account_session PRIMARY KEY (id), 
    CONSTRAINT fk_account_session_account_id_account FOREIGN KEY(account_id) REFERENCES account (id), 
    CONSTRAINT uq_account_session_token_hash UNIQUE (token_hash)
);

CREATE TABLE account_token (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    account_id BIGINT UNSIGNED NOT NULL, 
    type VARCHAR(20) NOT NULL, 
    new_email VARCHAR(254), 
    token_hash BINARY(32) NOT NULL, 
    expires_at DATETIME(6) NOT NULL, 
    used_at DATETIME(6), 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_account_token PRIMARY KEY (id), 
    CONSTRAINT ck_account_token_new_email CHECK ((type = 'change_email') = (new_email IS NOT NULL)), 
    CONSTRAINT ck_account_token_type CHECK (type IN ('verify_email', 'change_email', 'reset_password')), 
    CONSTRAINT fk_account_token_account_id_account FOREIGN KEY(account_id) REFERENCES account (id), 
    CONSTRAINT uq_account_token_token_hash UNIQUE (token_hash)
);

CREATE TABLE consent (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    account_id BIGINT UNSIGNED NOT NULL, 
    privacy_notice_id SMALLINT UNSIGNED NOT NULL, 
    purpose VARCHAR(30) NOT NULL, 
    granted_at DATETIME(6) NOT NULL, 
    revoked_at DATETIME(6), 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_consent PRIMARY KEY (id), 
    CONSTRAINT ck_consent_purpose CHECK (purpose IN ('general', 'face_photo', 'body_photo_avatar')), 
    CONSTRAINT ck_consent_revoked_after_granted CHECK (revoked_at IS NULL OR revoked_at >= granted_at), 
    CONSTRAINT fk_consent_account_id_account FOREIGN KEY(account_id) REFERENCES account (id), 
    CONSTRAINT fk_consent_privacy_notice_id_privacy_notice FOREIGN KEY(privacy_notice_id) REFERENCES privacy_notice (id)
);

UPDATE alembic_version SET version_num='5b3daaeeb39b' WHERE alembic_version.version_num = 'c49ce004a8d5';

-- Running upgrade 5b3daaeeb39b -> 24394785b821

CREATE TABLE color_season (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    code VARCHAR(10) NOT NULL, 
    name VARCHAR(20) NOT NULL, 
    CONSTRAINT pk_color_season PRIMARY KEY (id), 
    CONSTRAINT uq_color_season_code UNIQUE (code)
);

CREATE TABLE color_variant (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    color_season_id SMALLINT UNSIGNED NOT NULL, 
    code VARCHAR(20) NOT NULL, 
    name VARCHAR(30) NOT NULL, 
    CONSTRAINT pk_color_variant PRIMARY KEY (id), 
    CONSTRAINT fk_color_variant_color_season_id_color_season FOREIGN KEY(color_season_id) REFERENCES color_season (id), 
    CONSTRAINT uq_color_variant_code UNIQUE (code)
);

INSERT INTO color_season (id, code, name) VALUES (1, 'spring', 'Spring');

INSERT INTO color_season (id, code, name) VALUES (2, 'summer', 'Summer');

INSERT INTO color_season (id, code, name) VALUES (3, 'autumn', 'Autumn');

INSERT INTO color_season (id, code, name) VALUES (4, 'winter', 'Winter');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (1, 1, 'light_spring', 'Light Spring');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (2, 1, 'true_spring', 'True Spring');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (3, 1, 'bright_spring', 'Bright Spring');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (4, 2, 'light_summer', 'Light Summer');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (5, 2, 'true_summer', 'True Summer');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (6, 2, 'soft_summer', 'Soft Summer');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (7, 3, 'soft_autumn', 'Soft Autumn');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (8, 3, 'true_autumn', 'True Autumn');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (9, 3, 'deep_autumn', 'Deep Autumn');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (10, 4, 'deep_winter', 'Deep Winter');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (11, 4, 'true_winter', 'True Winter');

INSERT INTO color_variant (id, color_season_id, code, name) VALUES (12, 4, 'bright_winter', 'Bright Winter');

CREATE TABLE avatar (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    person_id BIGINT UNSIGNED NOT NULL, 
    model_path VARCHAR(255), 
    base_path VARCHAR(255), 
    body_fingerprint CHAR(64), 
    status VARCHAR(12) NOT NULL DEFAULT 'processing', 
    shape_source VARCHAR(20), 
    chest_factor NUMERIC(3, 2) NOT NULL DEFAULT (1.00), 
    waist_factor NUMERIC(3, 2) NOT NULL DEFAULT (1.00), 
    hips_factor NUMERIC(3, 2) NOT NULL DEFAULT (1.00), 
    arms_factor NUMERIC(3, 2) NOT NULL DEFAULT (1.00), 
    legs_factor NUMERIC(3, 2) NOT NULL DEFAULT (1.00), 
    bust_cm NUMERIC(4, 2) NOT NULL DEFAULT (0.00), 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_avatar PRIMARY KEY (id), 
    CONSTRAINT ck_avatar_shape_source CHECK (shape_source IN ('photo', 'manual', 'no_segmentation', 'error')), 
    CONSTRAINT ck_avatar_ready_has_model CHECK (status <> 'ready' OR model_path IS NOT NULL), 
    CONSTRAINT ck_avatar_status CHECK (status IN ('processing', 'ready', 'failed')), 
    CONSTRAINT ck_avatar_arms_factor CHECK (arms_factor BETWEEN 0.8 AND 1.7), 
    CONSTRAINT ck_avatar_bust_cm CHECK (bust_cm BETWEEN 0 AND 11), 
    CONSTRAINT ck_avatar_chest_factor CHECK (chest_factor BETWEEN 0.85 AND 1.4), 
    CONSTRAINT ck_avatar_hips_factor CHECK (hips_factor BETWEEN 0.85 AND 1.4), 
    CONSTRAINT ck_avatar_legs_factor CHECK (legs_factor BETWEEN 0.8 AND 1.5), 
    CONSTRAINT ck_avatar_waist_factor CHECK (waist_factor BETWEEN 0.8 AND 1.35), 
    CONSTRAINT fk_avatar_person_id_person FOREIGN KEY(person_id) REFERENCES person (id), 
    CONSTRAINT uq_avatar_person_id UNIQUE (person_id), 
    CONSTRAINT uq_avatar_uuid UNIQUE (uuid)
);

CREATE TABLE colorimetry (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    person_id BIGINT UNSIGNED NOT NULL, 
    color_variant_id SMALLINT UNSIGNED NOT NULL, 
    undertone VARCHAR(10) NOT NULL, 
    undertone_lean VARCHAR(4) NOT NULL, 
    undertone_strength VARCHAR(10) NOT NULL, 
    depth VARCHAR(5) NOT NULL, 
    contrast VARCHAR(6) NOT NULL, 
    undertone_score NUMERIC(4, 3) NOT NULL, 
    depth_score NUMERIC(4, 3) NOT NULL, 
    chroma_score NUMERIC(4, 3) NOT NULL, 
    confidence NUMERIC(3, 2) NOT NULL, 
    confidence_label VARCHAR(6) NOT NULL, 
    rules_version VARCHAR(20) NOT NULL, 
    analyzed_at DATETIME(6) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_colorimetry PRIMARY KEY (id), 
    CONSTRAINT ck_colorimetry_neutral_strength CHECK ((undertone = 'neutral') = (undertone_strength <> 'clear')), 
    CONSTRAINT ck_colorimetry_confidence_label CHECK (confidence_label IN ('low', 'medium', 'high')), 
    CONSTRAINT ck_colorimetry_contrast CHECK (contrast IN ('high', 'medium', 'soft')), 
    CONSTRAINT ck_colorimetry_depth CHECK (depth IN ('light', 'deep')), 
    CONSTRAINT ck_colorimetry_undertone CHECK (undertone IN ('warm', 'cool', 'neutral')), 
    CONSTRAINT ck_colorimetry_undertone_lean CHECK (undertone_lean IN ('warm', 'cool')), 
    CONSTRAINT ck_colorimetry_undertone_strength CHECK (undertone_strength IN ('clear', 'leaning', 'balanced')), 
    CONSTRAINT ck_colorimetry_chroma_score CHECK (chroma_score BETWEEN -1 AND 1), 
    CONSTRAINT ck_colorimetry_confidence CHECK (confidence BETWEEN 0 AND 1), 
    CONSTRAINT ck_colorimetry_depth_score CHECK (depth_score BETWEEN -1 AND 1), 
    CONSTRAINT ck_colorimetry_undertone_score CHECK (undertone_score BETWEEN -1 AND 1), 
    CONSTRAINT fk_colorimetry_color_variant_id_color_variant FOREIGN KEY(color_variant_id) REFERENCES color_variant (id), 
    CONSTRAINT fk_colorimetry_person_id_person FOREIGN KEY(person_id) REFERENCES person (id), 
    CONSTRAINT uq_colorimetry_person_id UNIQUE (person_id)
);

UPDATE alembic_version SET version_num='24394785b821' WHERE alembic_version.version_num = '5b3daaeeb39b';

-- Running upgrade 24394785b821 -> f44d6477fdba

CREATE TABLE category (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    code VARCHAR(20) NOT NULL, 
    name VARCHAR(40) NOT NULL, 
    CONSTRAINT pk_category PRIMARY KEY (id), 
    CONSTRAINT uq_category_code UNIQUE (code)
);

CREATE TABLE occasion (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    code VARCHAR(20) NOT NULL, 
    name VARCHAR(40) NOT NULL, 
    CONSTRAINT pk_occasion PRIMARY KEY (id), 
    CONSTRAINT uq_occasion_code UNIQUE (code)
);

CREATE TABLE season (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    code VARCHAR(10) NOT NULL, 
    name VARCHAR(20) NOT NULL, 
    CONSTRAINT pk_season PRIMARY KEY (id), 
    CONSTRAINT uq_season_code UNIQUE (code)
);

CREATE TABLE size (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    kind VARCHAR(10) NOT NULL, 
    code VARCHAR(10) NOT NULL, 
    sort_order SMALLINT UNSIGNED NOT NULL, 
    CONSTRAINT pk_size PRIMARY KEY (id), 
    CONSTRAINT ck_size_kind CHECK (kind IN ('clothing', 'shoes', 'one_size')), 
    CONSTRAINT uq_size_kind_code UNIQUE (kind, code)
);

CREATE TABLE style (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    code VARCHAR(20) NOT NULL, 
    name VARCHAR(40) NOT NULL, 
    CONSTRAINT pk_style PRIMARY KEY (id), 
    CONSTRAINT uq_style_code UNIQUE (code)
);

CREATE TABLE garment_type (
    id SMALLINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    category_id SMALLINT UNSIGNED NOT NULL, 
    code VARCHAR(20) NOT NULL, 
    name VARCHAR(40) NOT NULL, 
    slot VARCHAR(10) NOT NULL, 
    pipeline_code VARCHAR(20), 
    CONSTRAINT pk_garment_type PRIMARY KEY (id), 
    CONSTRAINT ck_garment_type_slot CHECK (slot IN ('torso', 'legs', 'feet', 'head', 'accessory')), 
    CONSTRAINT fk_garment_type_category_id_category FOREIGN KEY(category_id) REFERENCES category (id), 
    CONSTRAINT uq_garment_type_code UNIQUE (code)
);

INSERT INTO category (id, code, name) VALUES (1, 'top', 'Tops');

INSERT INTO category (id, code, name) VALUES (2, 'bottom', 'Bottoms');

INSERT INTO category (id, code, name) VALUES (3, 'outerwear', 'Outerwear');

INSERT INTO category (id, code, name) VALUES (4, 'shoes', 'Shoes');

INSERT INTO category (id, code, name) VALUES (5, 'accessory', 'Accessories');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (1, 1, 'tshirt', 'T-shirt', 'torso', 'tshirt');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (2, 1, 'tank_top', 'Tank top', 'torso', 'tank');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (3, 1, 'long_sleeve', 'Long sleeve', 'torso', 'longsleeve');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (4, 2, 'pants', 'Pants', 'legs', 'pants');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (5, 2, 'shorts', 'Shorts', 'legs', 'shorts');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (6, 3, 'jacket', 'Jacket', 'torso', 'jacket');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (7, 3, 'blazer', 'Blazer', 'torso', 'jacket');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (8, 4, 'shoes', 'Shoes', 'feet', 'shoes');

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (9, 5, 'cap', 'Cap', 'head', NULL);

INSERT INTO garment_type (id, category_id, code, name, slot, pipeline_code) VALUES (10, 5, 'earrings', 'Earrings', 'accessory', NULL);

INSERT INTO size (kind, code, sort_order) VALUES ('clothing', 'XS', 1);

INSERT INTO size (kind, code, sort_order) VALUES ('clothing', 'S', 2);

INSERT INTO size (kind, code, sort_order) VALUES ('clothing', 'M', 3);

INSERT INTO size (kind, code, sort_order) VALUES ('clothing', 'L', 4);

INSERT INTO size (kind, code, sort_order) VALUES ('clothing', 'XL', 5);

INSERT INTO size (kind, code, sort_order) VALUES ('clothing', 'XXL', 6);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '22', 1);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '22.5', 2);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '23', 3);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '23.5', 4);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '24', 5);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '24.5', 6);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '25', 7);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '25.5', 8);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '26', 9);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '26.5', 10);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '27', 11);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '27.5', 12);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '28', 13);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '28.5', 14);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '29', 15);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '29.5', 16);

INSERT INTO size (kind, code, sort_order) VALUES ('shoes', '30', 17);

INSERT INTO size (kind, code, sort_order) VALUES ('one_size', 'ONE', 1);

INSERT INTO season (id, code, name) VALUES (1, 'spring', 'Spring');

INSERT INTO season (id, code, name) VALUES (2, 'summer', 'Summer');

INSERT INTO season (id, code, name) VALUES (3, 'autumn', 'Autumn');

INSERT INTO season (id, code, name) VALUES (4, 'winter', 'Winter');

INSERT INTO style (id, code, name) VALUES (1, 'classic', 'Classic');

INSERT INTO style (id, code, name) VALUES (2, 'relaxed', 'Relaxed');

INSERT INTO style (id, code, name) VALUES (3, 'minimal', 'Minimal');

INSERT INTO occasion (id, code, name) VALUES (1, 'work', 'Work');

INSERT INTO occasion (id, code, name) VALUES (2, 'weekend', 'Weekend');

INSERT INTO occasion (id, code, name) VALUES (3, 'party', 'Party');

INSERT INTO occasion (id, code, name) VALUES (4, 'formal', 'Formal');

INSERT INTO occasion (id, code, name) VALUES (5, 'sport', 'Sport');

CREATE TABLE garment (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    person_id BIGINT UNSIGNED NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    garment_type_id SMALLINT UNSIGNED NOT NULL, 
    fit VARCHAR(8) NOT NULL DEFAULT 'regular', 
    size_id SMALLINT UNSIGNED, 
    brand VARCHAR(80), 
    primary_color_hex CHAR(7), 
    secondary_color_hex CHAR(7), 
    is_favorite BOOL NOT NULL DEFAULT false, 
    model_status VARCHAR(12) NOT NULL DEFAULT 'processing', 
    front_crop_path VARCHAR(255), 
    back_crop_path VARCHAR(255), 
    mesh_path VARCHAR(255), 
    model_path VARCHAR(255), 
    body_fingerprint CHAR(64), 
    pipeline_info JSON, 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    deleted_at DATETIME(6), 
    CONSTRAINT pk_garment PRIMARY KEY (id), 
    CONSTRAINT ck_garment_fit CHECK (fit IN ('tight', 'regular', 'loose')), 
    CONSTRAINT ck_garment_ready_has_model CHECK (model_status <> 'ready' OR model_path IS NOT NULL), 
    CONSTRAINT ck_garment_model_status CHECK (model_status IN ('processing', 'ready', 'failed', 'unsupported')), 
    CONSTRAINT ck_garment_primary_color_hex CHECK (primary_color_hex REGEXP '^#[0-9a-fA-F]{6}$'), 
    CONSTRAINT ck_garment_secondary_color_hex CHECK (secondary_color_hex REGEXP '^#[0-9a-fA-F]{6}$'), 
    CONSTRAINT ck_garment_secondary_needs_primary CHECK (secondary_color_hex IS NULL OR primary_color_hex IS NOT NULL), 
    CONSTRAINT fk_garment_garment_type_id_garment_type FOREIGN KEY(garment_type_id) REFERENCES garment_type (id), 
    CONSTRAINT fk_garment_person_id_person FOREIGN KEY(person_id) REFERENCES person (id), 
    CONSTRAINT fk_garment_size_id_size FOREIGN KEY(size_id) REFERENCES size (id), 
    CONSTRAINT uq_garment_uuid UNIQUE (uuid)
);

CREATE TABLE garment_season (
    garment_id BIGINT UNSIGNED NOT NULL, 
    season_id SMALLINT UNSIGNED NOT NULL, 
    CONSTRAINT pk_garment_season PRIMARY KEY (garment_id, season_id), 
    CONSTRAINT fk_garment_season_garment_id_garment FOREIGN KEY(garment_id) REFERENCES garment (id) ON DELETE CASCADE, 
    CONSTRAINT fk_garment_season_season_id_season FOREIGN KEY(season_id) REFERENCES season (id)
);

CREATE TABLE garment_style (
    garment_id BIGINT UNSIGNED NOT NULL, 
    style_id SMALLINT UNSIGNED NOT NULL, 
    CONSTRAINT pk_garment_style PRIMARY KEY (garment_id, style_id), 
    CONSTRAINT fk_garment_style_garment_id_garment FOREIGN KEY(garment_id) REFERENCES garment (id) ON DELETE CASCADE, 
    CONSTRAINT fk_garment_style_style_id_style FOREIGN KEY(style_id) REFERENCES style (id)
);

UPDATE alembic_version SET version_num='f44d6477fdba' WHERE alembic_version.version_num = '24394785b821';

-- Running upgrade f44d6477fdba -> b95edf50d061

CREATE TABLE outfit (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    person_id BIGINT UNSIGNED NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    occasion_id SMALLINT UNSIGNED, 
    image_path VARCHAR(255), 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    deleted_at DATETIME(6), 
    CONSTRAINT pk_outfit PRIMARY KEY (id), 
    CONSTRAINT fk_outfit_occasion_id_occasion FOREIGN KEY(occasion_id) REFERENCES occasion (id), 
    CONSTRAINT fk_outfit_person_id_person FOREIGN KEY(person_id) REFERENCES person (id), 
    CONSTRAINT uq_outfit_uuid UNIQUE (uuid)
);

CREATE TABLE outfit_garment (
    outfit_id BIGINT UNSIGNED NOT NULL, 
    garment_id BIGINT UNSIGNED NOT NULL, 
    layer TINYINT UNSIGNED NOT NULL DEFAULT 0, 
    CONSTRAINT pk_outfit_garment PRIMARY KEY (outfit_id, garment_id), 
    CONSTRAINT fk_outfit_garment_garment_id_garment FOREIGN KEY(garment_id) REFERENCES garment (id) ON DELETE CASCADE, 
    CONSTRAINT fk_outfit_garment_outfit_id_outfit FOREIGN KEY(outfit_id) REFERENCES outfit (id) ON DELETE CASCADE
);

UPDATE alembic_version SET version_num='b95edf50d061' WHERE alembic_version.version_num = 'f44d6477fdba';

-- Running upgrade b95edf50d061 -> 622aadd06181

CREATE TABLE favorite_store (
    person_id BIGINT UNSIGNED NOT NULL, 
    store_id BIGINT UNSIGNED NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_favorite_store PRIMARY KEY (person_id, store_id), 
    CONSTRAINT fk_favorite_store_person_id_person FOREIGN KEY(person_id) REFERENCES person (id) ON DELETE CASCADE, 
    CONSTRAINT fk_favorite_store_store_id_store FOREIGN KEY(store_id) REFERENCES store (id) ON DELETE CASCADE
);

CREATE TABLE listing (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    account_id BIGINT UNSIGNED NOT NULL, 
    garment_id BIGINT UNSIGNED, 
    title VARCHAR(80) NOT NULL, 
    description VARCHAR(1000) NOT NULL, 
    garment_type_id SMALLINT UNSIGNED NOT NULL, 
    size_id SMALLINT UNSIGNED NOT NULL, 
    brand VARCHAR(80), 
    item_condition VARCHAR(15) NOT NULL, 
    price NUMERIC(10, 2) NOT NULL, 
    currency CHAR(3) NOT NULL DEFAULT 'MXN', 
    status VARCHAR(10) NOT NULL DEFAULT 'draft', 
    shows_phone BOOL NOT NULL DEFAULT false, 
    shows_email BOOL NOT NULL DEFAULT true, 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    deleted_at DATETIME(6), 
    CONSTRAINT pk_listing PRIMARY KEY (id), 
    CONSTRAINT ck_listing_currency CHECK (currency IN ('MXN')), 
    CONSTRAINT ck_listing_item_condition CHECK (item_condition IN ('new_with_tags', 'like_new', 'very_good', 'good', 'fair')), 
    CONSTRAINT ck_listing_status CHECK (status IN ('draft', 'published', 'sold', 'withdrawn')), 
    CONSTRAINT ck_listing_price CHECK (price > 0), 
    CONSTRAINT ck_listing_has_contact CHECK (shows_phone OR shows_email), 
    CONSTRAINT fk_listing_account_id_account FOREIGN KEY(account_id) REFERENCES account (id), 
    CONSTRAINT fk_listing_garment_id_garment FOREIGN KEY(garment_id) REFERENCES garment (id) ON DELETE SET NULL, 
    CONSTRAINT fk_listing_garment_type_id_garment_type FOREIGN KEY(garment_type_id) REFERENCES garment_type (id), 
    CONSTRAINT fk_listing_size_id_size FOREIGN KEY(size_id) REFERENCES size (id), 
    CONSTRAINT uq_listing_uuid UNIQUE (uuid)
);

CREATE INDEX ix_listing_status_created_at ON listing (status, created_at);

CREATE TABLE favorite_listing (
    person_id BIGINT UNSIGNED NOT NULL, 
    listing_id BIGINT UNSIGNED NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_favorite_listing PRIMARY KEY (person_id, listing_id), 
    CONSTRAINT fk_favorite_listing_listing_id_listing FOREIGN KEY(listing_id) REFERENCES listing (id) ON DELETE CASCADE, 
    CONSTRAINT fk_favorite_listing_person_id_person FOREIGN KEY(person_id) REFERENCES person (id) ON DELETE CASCADE
);

CREATE TABLE listing_photo (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    listing_id BIGINT UNSIGNED NOT NULL, 
    photo_path VARCHAR(255) NOT NULL, 
    sort_order TINYINT UNSIGNED NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_listing_photo PRIMARY KEY (id), 
    CONSTRAINT fk_listing_photo_listing_id_listing FOREIGN KEY(listing_id) REFERENCES listing (id), 
    CONSTRAINT uq_listing_photo_listing_id_sort_order UNIQUE (listing_id, sort_order)
);

UPDATE alembic_version SET version_num='622aadd06181' WHERE alembic_version.version_num = 'b95edf50d061';

-- Running upgrade 622aadd06181 -> 1aeefd93ef56

CREATE TABLE friendship (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    requester_id BIGINT UNSIGNED NOT NULL, 
    addressee_id BIGINT UNSIGNED NOT NULL, 
    status VARCHAR(10) NOT NULL DEFAULT 'pending', 
    responded_at DATETIME(6), 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    CONSTRAINT pk_friendship PRIMARY KEY (id), 
    CONSTRAINT ck_friendship_responded_at CHECK ((status = 'pending') = (responded_at IS NULL)), 
    CONSTRAINT ck_friendship_status CHECK (status IN ('pending', 'accepted', 'rejected')), 
    CONSTRAINT ck_friendship_not_self CHECK (requester_id <> addressee_id), 
    CONSTRAINT fk_friendship_addressee_id_person FOREIGN KEY(addressee_id) REFERENCES person (id) ON DELETE CASCADE, 
    CONSTRAINT fk_friendship_requester_id_person FOREIGN KEY(requester_id) REFERENCES person (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX uq_friendship_pair ON friendship ((least(requester_id, addressee_id)), (greatest(requester_id, addressee_id)));

CREATE TABLE plan (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, 
    host_id BIGINT UNSIGNED NOT NULL, 
    title VARCHAR(80) NOT NULL, 
    outfit_id BIGINT UNSIGNED, 
    starts_at DATETIME(6) NOT NULL, 
    uuid BINARY(16) NOT NULL, 
    created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), 
    updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6), 
    deleted_at DATETIME(6), 
    CONSTRAINT pk_plan PRIMARY KEY (id), 
    CONSTRAINT fk_plan_host_id_person FOREIGN KEY(host_id) REFERENCES person (id), 
    CONSTRAINT fk_plan_outfit_id_outfit FOREIGN KEY(outfit_id) REFERENCES outfit (id) ON DELETE SET NULL, 
    CONSTRAINT uq_plan_uuid UNIQUE (uuid)
);

CREATE TABLE plan_participant (
    plan_id BIGINT UNSIGNED NOT NULL, 
    person_id BIGINT UNSIGNED NOT NULL, 
    outfit_id BIGINT UNSIGNED, 
    status VARCHAR(10) NOT NULL DEFAULT 'invited', 
    CONSTRAINT pk_plan_participant PRIMARY KEY (plan_id, person_id), 
    CONSTRAINT ck_plan_participant_status CHECK (status IN ('invited', 'accepted', 'declined')), 
    CONSTRAINT fk_plan_participant_outfit_id_outfit FOREIGN KEY(outfit_id) REFERENCES outfit (id) ON DELETE SET NULL, 
    CONSTRAINT fk_plan_participant_person_id_person FOREIGN KEY(person_id) REFERENCES person (id) ON DELETE CASCADE, 
    CONSTRAINT fk_plan_participant_plan_id_plan FOREIGN KEY(plan_id) REFERENCES plan (id) ON DELETE CASCADE
);

UPDATE alembic_version SET version_num='1aeefd93ef56' WHERE alembic_version.version_num = '622aadd06181';

-- Running upgrade 1aeefd93ef56 -> 0c70ee75e8ff

INSERT INTO privacy_notice (version, document_path, effective_from) VALUES ('0.2', 'legal/aviso-privacidad-0.2.md', '2026-12-03 00:00:00');

UPDATE alembic_version SET version_num='0c70ee75e8ff' WHERE alembic_version.version_num = '1aeefd93ef56';
