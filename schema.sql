CREATE TABLE IF NOT EXISTS documents(id text primary key,batch text,name text,ext text,hash text,status text,done integer,error text,created double precision);
CREATE TABLE IF NOT EXISTS sources(doc text references documents(id),n integer,location text,body text,primary key(doc,n));
CREATE TABLE IF NOT EXISTS invoices(id text primary key,doc text references documents(id),revision integer,payload text,refs text,errors text);
CREATE TABLE IF NOT EXISTS history(doc text references documents(id),created double precision,event text);
CREATE INDEX IF NOT EXISTS invoices_doc ON invoices(doc);
CREATE INDEX IF NOT EXISTS docs_batch ON documents(batch);
CREATE TABLE IF NOT EXISTS embeddings(doc text references documents(id),model text,digest text,vector text,primary key(doc,model,digest));
