# Hands-on | Inferência privada com Amazon Bedrock, AWS PrivateLink e pseudonimização local de dados pessoais

[English](README.md) · **VaultBridge** · AIP-C01 · Task 2.3 · Skill 2.3.4

Ao resumir uma solicitação de crédito, vale separar os dados que ajudam a explicar o pedido dos que apenas identificam o cliente. Como fazer essa separação antes de enviar o texto ao modelo?

## Conhecendo o VaultBridge

O VaultBridge é uma aplicação que ajuda uma agência bancária a transformar uma solicitação de crédito em uma nota interna. Para escrever o resumo, o modelo precisa conhecer o pedido, mas pode trabalhar sem o nome, o CPF e a conta da cliente.

Vamos acompanhar a solicitação fictícia de Mariana Costa. Um programa em Python troca os identificadores por apelidos antes de chamar o Nova Micro. Quando a resposta volta, o programa restaura apenas o nome. A decisão de crédito fica fora do exercício.

Na AWS, uma instância EC2 simula a agência. Você vai conferir o texto enviado ao modelo e interromper a conexão privada para descobrir o que a rede protege e o que depende do código.

#### Conhecendo a estrutura do projeto

📂 **bedrock-private-inference-lab/**<br>
├─ 📄 [`lab.py`](lab.py) — define e implanta a stack<br>
├─ 📄 [`code/worker.py`](code/worker.py) — substitui dados pessoais por apelidos<br>
└─ 📄 [`tests.py`](tests.py) — testa o contrato localmente

☁️ **O que vamos criar na AWS?**

A implantação começa com `lab.py deploy`. Uma instância EC2 simula uma agência em uma VPC isolada. Um endpoint de interface conecta a instância ao Bedrock e uma função IAM autoriza a inferência.

**35–50 minutos · us-east-1 · laboratório independente.** Para explorar a execução gravada, baixe o repositório e abra [vaultbridge.html](vaultbridge.html) no navegador. Clique em **Next** para avançar. A página funciona sem rede.


![Mariana pediu R$ 35.000 e informou renda mensal de R$ 12.500.](images/shot1.png)

*Mariana pediu R$ 35.000 e informou renda mensal de R$ 12.500.*

## Arquitetura · DNS privado e inferência regional no Bedrock

![VaultBridge · Caminho privado de inferência e exportação separada do relatório fictício.](architecture/flow-pt.png)

*VaultBridge · Caminho privado de inferência e exportação separada do relatório fictício.*

1. **Implantação.** No CloudShell, o [lab.py](lab.py) pede ao CloudFormation uma VPC isolada, sub-rede, grupos de segurança, endpoint, papel de execução, perfil e instância EC2.
2. **Preparo.** Os dados do usuário da EC2 iniciam o [worker.py](code/worker.py) no Amazon Linux 2023. A instância simula uma agência. O processo monta em memória a associação entre valores e apelidos. Os marcadores fixos servem apenas para este registro fictício.
3. **Conexão.** O DNS privado resolve o nome regional do runtime para a interface na sub-rede. Os grupos de segurança permitem TCP 443 da instância até essa interface.
4. **Inferência.** A API [Converse](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) exige bedrock:InvokeModel. As políticas do endpoint e do papel permitem o Nova Micro regional. O papel exige esse endpoint e us-east-1. O lab não usa perfil de inferência entre regiões.
5. **Retorno.** A resposta volta pela mesma conexão TLS. Só o marcador de pessoa pode ser substituído. Confira os dois valores manualmente.
6. **Conferência.** O CloudShell lê o relatório fictício pela saída do console da EC2. Esse caminho de gerenciamento inclui o nome restaurado. Base64 e compressão não protegem o conteúdo. Nunca use dados reais aqui.

## Pré-requisitos

- [ ] Entre em uma conta AWS de testes. Selecione **US East (N. Virginia)** e procure Nova Micro em Amazon Bedrock → Model catalog. Confira o acesso regional a `amazon.nova-micro-v1:0` e se a configuração de logs de invocação é adequada para testes fictícios.
- [ ] Revise o template em lab.py com o administrador. Você precisa gerenciar stacks, criar, consultar e remover recursos EC2/VPC, usar GetConsoleOutput, ler o parâmetro público da AMI no SSM e criar, passar e remover o papel IAM e seu perfil. Confira as cotas para uma VPC, um endpoint de interface e uma t3.micro.
- [ ] Abra o [AWS CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/getting-started.html) padrão na barra do console. Aguarde o terminal. Use uma pasta nova e acesso ao GitHub. Preserve o arquivo oculto da stack até a exclusão. Não é preciso instalar a CLI localmente nem criar chave SSH.

**Orçamento · dezembro de 2026.** Reserve de US$ 0 a US$ 1 para uma execução curta em uma zona, com menos de uma hora e limpeza imediata. É uma estimativa. Consulte [PrivateLink](https://aws.amazon.com/privatelink/pricing/), [EC2](https://aws.amazon.com/ec2/pricing/on-demand/), [EBS](https://aws.amazon.com/ebs/pricing/) e [Bedrock](https://aws.amazon.com/bedrock/pricing/). Mesmo com a parada agendada para 45 minutos, o disco e o endpoint podem continuar gerando custos.

<details><summary>Fluxo editável · Mermaid</summary>

```mermaid
flowchart LR
  CS[CloudShell] --> CF[CloudFormation]
  subgraph VPC
  CF --> EC2[EC2 · agência simulada]
  EC2 -->|Marcadores via TLS| VPCE[PrivateLink]
  end
  VPCE --> B[Bedrock]
  B -->|Resposta| VPCE
  VPCE --> EC2
  EC2 -. Relatório fictício .-> CS
```

</details>

## Passo a passo

### 1. Teste os campos permitidos e crie a stack

```bash
git clone https://github.com/higorbarbosa/bedrock-private-inference-lab.git vb234
cd vb234
ls -1
```

Confira se a listagem inclui `lab.py`. Se faltar, confira a pasta com `pwd` antes de continuar.

```bash
python3 tests.py -v
python3 -u lab.py deploy
```

Espere quatro testes aprovados. Em CloudFormation → Stacks, procure o nome vaultbridge exibido no terminal. Em Events, aguarde CREATE_COMPLETE. O perfil pode levar alguns minutos. CAPABILITY_IAM reconhece a criação de um papel com permissões específicas. Em caso de falha, confira o recurso em Events antes de alterar permissões.

![Os quatro testes de contrato passaram no CloudShell.](images/aws6.png)

*Os quatro testes de contrato passaram no CloudShell.*


![Em Parameters, o caminho do SSM é resolvido para a imagem do Amazon Linux usada.](images/aws2.png)

*Em Parameters, o caminho do SSM é resolvido para a imagem do Amazon Linux usada.*


![Template mostra o bloco da VPC e as duas configurações de DNS.](images/aws4.png)

*Template mostra o bloco da VPC e as duas configurações de DNS.*


### 2. Colete as evidências da sua execução

```bash
python3 -u lab.py inspect
python3 dashboard.py
realpath vaultbridge.html
```

O comando inspect aguarda a inicialização e salva result.json. No CloudShell selecione **Actions → Download file**, cole o caminho completo do HTML e abra o arquivo localmente. As próximas telas mostram nossa execução. Endereços, texto e tempos podem mudar. O painel reproduz evidências. Trocar de aba não chama o modelo.

### 3. Confira o que sai da agência

Em **Intake**, clique em Next. Compare cada identificador com o JSON de saída. Nome, CPF e conta têm marcadores diferentes. Mantivemos os valores financeiros de propósito. Combinados com outros dados, eles ainda podem identificar alguém.


![A lista de campos não aceita texto livre.](images/shot2.png)

*A lista de campos não aceita texto livre.*


![Os três identificadores são substituídos antes da serialização.](images/shot3.png)

*Os três identificadores são substituídos antes da serialização.*


![O registro enviado contém apenas marcadores e valores financeiros.](images/shot4.png)

*O registro enviado contém apenas marcadores e valores financeiros.*


```bash
jq '{masked, raw, extra, region, prompt}' result.json
```

![Compare as rejeições locais com o prompt enviado.](images/aws8.png)

*Compare as rejeições locais com o prompt enviado.*

### 4. Comprove o caminho privado

Selecione **Network**. No console, acesse EC2 → Instances e procure o ID de result.json. Em Networking confira Public IPv4 address. Abra a Route table da sub-rede. Verifique os dois itens, pois uma máquina sem IP público ainda poderia usar uma rota NAT.


![A agência tem endereço privado e nenhum IPv4 público.](images/shot5.png)

*A agência tem endereço privado e nenhum IPv4 público.*


![O único destino IPv4 é o bloco local da VPC.](images/shot6.png)

*O único destino IPv4 é o bloco local da VPC.*

Em VPC → Endpoints, selecione o ID vpce correspondente e procure o sufixo **bedrock-runtime**. Abra a interface de rede e confira seu IP privado. Sem [DNS privado](https://docs.aws.amazon.com/bedrock/latest/userguide/vpc-interface-endpoints.html), o nome padrão poderia resolver fora da sub-rede e o programa interromperia o fluxo antes da inferência.


![Confira o estado available e o DNS privado habilitado.](images/shot7.png)

*Confira o estado available e o DNS privado habilitado.*


![Nesta execução, as duas consultas apontaram para 10.76.1.21.](images/shot8.png)

*Nesta execução, as duas consultas apontaram para 10.76.1.21.*


```bash
jq '{instance, privateIp, publicIp, routes, endpoint, address, dns, service}' result.json
```

![O IP resolvido pela aplicação coincide com o informado pela EC2.](images/aws7.png)

*O IP resolvido pela aplicação coincide com o informado pela EC2.*

### 5. Identifique qual controle rejeitou cada solicitação

Clique em **Controls**. Os três primeiros testes rodam inteiramente em Python. O campo extra e o registro bruto recebem a mesma mensagem porque ambos violam a estrutura de saída. Nenhuma requisição chega a outra região.


![O registro sem tratamento falha na validação de identidade.](images/shot9.png)

*O registro sem tratamento falha na validação de identidade.*


![O campo notes altera a estrutura e impede o envio.](images/shot10.png)

*O campo notes altera a estrutura e impede o envio.*


![A aplicação recusou us-west-2 antes da chamada.](images/shot11.png)

*A aplicação recusou us-west-2 antes da chamada.*

Os dois testes seguintes usam a rede. Em caso de timeout, comece pelas rotas e grupos de segurança. Um erro de autorização mostra que o serviço respondeu. Confira o IAM e a política do endpoint antes de mudar permissões.


![A porta TCP 444 expirou. O endpoint continuou disponível.](images/shot12.png)

*A porta TCP 444 expirou. O endpoint continuou disponível.*


![A tentativa com Nova Lite chegou ao serviço e retornou AccessDeniedException.](images/shot13.png)

*A tentativa com Nova Lite chegou ao serviço e retornou AccessDeniedException.*


```bash
jq '{offline, denied, live, final}' result.json
```

![O mesmo relatório distingue falha de transporte, acesso negado e sucesso.](images/aws9.png)

*O mesmo relatório distingue falha de transporte, acesso negado e sucesso.*

### 6. Leia a resposta e interprete os tempos

Em **Inference**, compare a frase com o formulário. Procure o marcador da pessoa, a renda de R$ 12.500 e o pedido de R$ 35.000. Mesmo uma frase bem escrita pode inverter os valores.


![A resposta conserva o marcador de pessoa e os dois valores.](images/shot14.png)

*A resposta conserva o marcador de pessoa e os dois valores.*


![O Converse informou 98 tokens de entrada e 39 de saída.](images/shot15.png)

*O Converse informou 98 tokens de entrada e 39 de saída.*


![Nesta amostra, o preparo levou 0,015 ms e a restauração levou 0,201 ms.](images/shot16.png)

*Nesta amostra, o preparo levou 0,015 ms e a restauração levou 0,201 ms.*


```bash
jq '{tokenize_ms, elapsed_ms: .live.ms, service: .live.metrics, restore_ms, tokens: .live.usage}' result.json
```

![O tempo do serviço está incluído no intervalo da CLI.](images/aws10.png)

*O tempo do serviço está incluído no intervalo da CLI.*

A CLI levou 782 ms, incluindo 266 ms informados pelo Bedrock. A diferença de 516 ms também inclui iniciar o processo, obter credenciais, assinar e serializar a requisição. Não medimos a latência de rede isoladamente. Uma chamada bem-sucedida não determina o p95. A primeira tentativa trouxe um erro genérico da CLI. Isolamos o teste de porta e melhoramos o diagnóstico antes de substituir a instância. A causa inicial ficou indeterminada.

### 7. Recupere o nome e audite o prompt

Abra **Return**. O programa aceita uma única ocorrência do marcador de pessoa e rejeita outros campos entre colchetes. Em produção, valide a resposta com um esquema, vincule marcadores aleatórios a cada requisição e restrinja quem pode recuperar os valores.


![Só o nome de Mariana volta para a frase.](images/shot17.png)

*Só o nome de Mariana volta para a frase.*


![Compare a resposta original com o resumo do analista.](images/shot18.png)

*Compare a resposta original com o resumo do analista.*


![A busca literal abrange apenas o prompt enviado.](images/shot19.png)

*A busca literal abrange apenas o prompt enviado.*

### 8. Remova a stack

```bash
python3 -u lab.py cleanup
```


![Execute cleanup na pasta que contém o ID da stack.](images/shot20.png)

*Execute cleanup na pasta que contém o ID da stack.*


![Resources durante a exclusão. Runtime é o endpoint e BranchV2 representa a agência.](images/aws3.png)

*Resources durante a exclusão. Runtime é o endpoint e BranchV2 representa a agência.*


![Na limpeza, o papel já havia sido removido enquanto a exclusão do endpoint continuava.](images/aws1.png)

*Na limpeza, o papel já havia sido removido enquanto a exclusão do endpoint continuava.*


![O CloudFormation confirmou DELETE_COMPLETE para vaultbridge-1c56fee6.](images/aws11.png)

*O CloudFormation confirmou DELETE_COMPLETE para vaultbridge-1c56fee6.*

Mantenha o CloudShell aberto até DELETE_COMPLETE. Se a espera falhar, confira CloudFormation → Events. Se perder .vaultbridge, identifique a stack exata em us-east-1 e escolha Delete. Confira se o endpoint sumiu da VPC e se a EC2 foi encerrada. Remova os relatórios locais ao terminar.

## Solução de problemas

- **Sem relatório.** O comando inspect lê o console serial. Aguarde o cloud-init, confira a instância e repita inspect. Ele só lê resultados. Se live trouxer erro, revise região, papel, modelo e DNS antes de recriar. Nunca publique diagnósticos completos em issues.
- **Resposta incorreta.** Confira a entrada, o motivo da parada e a quantidade de marcadores. Se faltar o marcador, encaminhe para revisão humana. Nunca deduza a identidade.

## Dicas para o exame AIP-C01

- **Dados precisam ficar na empresa.** Execute a validação e mantenha o mapa no ambiente local antes da transmissão. Para conexão privada, avalie Direct Connect, rotas e encaminhamento DNS para o endpoint. Preserve o TLS. Aqui a agência foi simulada em EC2 com dados fictícios no script e no relatório.
- **Restrição regional.** Confira destino da inferência, perfis e localização dos logs. Uma SCP do Organizations pode restringir permissões em contas-membro. A validação regional da aplicação tem alcance bem menor.
- **Latência na borda.** Compare processamento local no Outposts, Local Zones metropolitanas e Wavelength na rede da operadora. Meça o caminho inteiro. A chamada ao modelo regional ainda acrescenta tempo.

## Resumo

O nome de Mariana apareceu no resumo porque a agência o restaurou depois da inferência. O PrivateLink forneceu conectividade, o IAM limitou o modelo e a aplicação controlou os campos. A pseudonimização é reversível. Este exercício, por si só, não comprova conformidade regulatória.
